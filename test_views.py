import asyncio
import json
import os
import struct
import subprocess
import tempfile
import unittest
from contextlib import ExitStack
from io import BytesIO
from pathlib import Path

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

from example import create
from normalize import fixed
from replay import replay
from replay_server import Cursor, handle
from views import depth, frames, l4, midpoint, trades


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = Path(os.environ["BOOK"])
        cls.root = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.root.cleanup)
        cls.folder = Path(cls.root.name) / "demo"
        cls.cfg = create(cls.binary, cls.folder)
        cls.raw = (cls.folder / "output").read_bytes()
        cls.states = list(frames(BytesIO(cls.raw)))

    def test_normalization(self):
        self.assertEqual(fixed("184467440737.09551615"), 2**64 - 1)
        self.assertEqual(fixed("1.000000000"), 100000000)
        for text in ["-1", "NaN", "1e8", "0.000000001", "184467440737.09551616"]:
            with self.assertRaises(ValueError):
                fixed(text)

    def test_aligned_markets(self):
        cfg = {**self.cfg, "SECOND": {"output": self.folder / "output"}}
        with ExitStack() as stack:
            c = Cursor(cfg, stack)
            self.assertEqual(
                c.project({"type": "allMids"})["mids"],
                {"DEMO": "99.5", "SECOND": "99.5"},
            )
            self.assertTrue(c.advance())
            self.assertEqual(
                c.project({"type": "feedHealth"})["heights"], {"DEMO": 11, "SECOND": 11}
            )
            self.assertEqual(c.project({"type": "fills", "coin": "SECOND"}), [])

    def test_incomplete_market_fails_closed(self):
        part = self.folder / "only-first"
        part.write_bytes(self.raw[:224])
        with ExitStack() as stack:
            c = Cursor({**self.cfg, "SECOND": {"output": part}}, stack)
            with self.assertRaises(ValueError):
                c.advance()
            self.assertEqual(c.books["DEMO"].height, 10)

    def test_unaligned_context(self):
        bad = self.folder / "wrong-height"
        bad.write_text('{"height":999}\n')
        with ExitStack() as stack, self.assertRaises(ValueError):
            Cursor({"DEMO": {"output": self.folder / "output", "events": bad}}, stack)

    def test_priority(self):
        self.assertEqual(
            [o["oid"] for o in l4(self.states[1], "DEMO", 0)[0]], [1, 4, 2]
        )
        self.assertEqual(len(l4(self.states[1], "DEMO", 1)[0]), 1)
        self.assertEqual(midpoint(self.states[0]), "99.5")
        self.assertEqual(
            depth(self.states[1].levels)[0][0], {"px": "99", "sz": "3.5", "n": 3}
        )
        self.assertEqual(depth(self.states[1].levels, 0), [[], []])

    def test_bucket(self):
        sides = ([(0, 123456789, 2, 1), (0, 123450000, 5, 2)], [(1, 125000001, 3, 1)])
        self.assertEqual(
            depth(sides, 1, 5, 5),
            [
                [{"px": "1.2345", "sz": "0.00000007", "n": 3}],
                [{"px": "1.2505", "sz": "0.00000003", "n": 1}],
            ],
        )
        for args in [(101, None, None), (5, 4, 2), (1, 6, None), (True, 2, None)]:
            with self.assertRaises(ValueError):
                depth(sides, *args)

    def test_corruption(self):
        for data in [
            self.raw[:-1],
            self.raw + self.raw,
            self.raw[:32] + bytes(32) + self.raw[64:],
            self.raw[:112] + bytes(8) + self.raw[120:],
        ]:
            with self.assertRaises(ValueError):
                list(frames(BytesIO(data)))

    def test_atomic(self):
        bad = self.folder / "bad"
        bad.write_bytes(
            (self.folder / "input").read_bytes() + struct.pack("<6Q", 4, 0, 14, 0, 0, 0)
        )
        dest = self.folder / "absent"
        with self.assertRaises(subprocess.CalledProcessError):
            replay(self.binary, bad, dest)
        self.assertFalse(dest.exists())
        with self.assertRaises(FileExistsError):
            replay(self.binary, bad, self.folder / "output")

    def test_filters(self):
        with ExitStack() as stack:
            c = Cursor(self.cfg, stack)
            c.advance()
            self.assertEqual(len(c.project({"type": "trades"})), 1)
            self.assertEqual(c.project({"type": "twap", "user": "seller"}), [])
            self.assertEqual(len(c.project({"type": "twap", "user": "buyer"})), 1)
            fills = c.project({"type": "fills"})
            self.assertEqual(list(trades(fills[:1])), [])
            self.assertEqual(list(trades(fills + fills)), [])

    def test_websocket(self):
        async def test():
            async with serve(lambda ws: handle(ws, self.cfg), "127.0.0.1", 0) as srv:
                port = srv.sockets[0].getsockname()[1]
                async with connect(f"ws://127.0.0.1:{port}/ws", proxy=None) as ws:

                    async def receive():
                        return json.loads(await asyncio.wait_for(ws.recv(), 5))

                    await ws.send("{}")
                    self.assertEqual((await receive())["channel"], "error")
                    subs = []
                    for name in [
                        "l2Book",
                        "l4Book",
                        "bbo",
                        "allMids",
                        "feedHealth",
                        "fills",
                        "trades",
                        "twap",
                    ]:
                        sub = {"type": name}
                        if name in ["l2Book", "l4Book", "bbo"]:
                            sub["coin"] = "DEMO"
                        if name == "l4Book":
                            sub["n_levels"] = 0
                        subs.append(sub)
                        await ws.send(
                            json.dumps({"method": "subscribe", "subscription": sub})
                        )
                        self.assertEqual(
                            (await receive())["channel"], "subscriptionResponse"
                        )
                        self.assertEqual((await receive())["channel"], name)
                    await ws.send('{"method":"next"}')
                    out = {}
                    for _ in subs:
                        msg = await receive()
                        out[msg["channel"]] = msg["data"]
                    self.assertEqual(out["l4Book"]["Updates"]["height"], 11)
                    self.assertEqual(out["allMids"]["mids"]["DEMO"], "99.5")
                    self.assertEqual(out["bbo"]["ask_sz"], "2.5")
                    self.assertEqual(len(out["fills"]), 2)
                    self.assertEqual(out["trades"][0]["users"], ["buyer", "seller"])
                    self.assertFalse(out["feedHealth"]["live"])
                    for sub in subs:
                        await ws.send(
                            json.dumps({"method": "unsubscribe", "subscription": sub})
                        )
                        self.assertEqual(
                            (await receive())["channel"], "subscriptionResponse"
                        )
                    await ws.send('{"method":"next"}')
                    await ws.send('{"method":"next"}')
                    self.assertEqual((await receive())["data"]["status"], "end")

        asyncio.run(test())


if __name__ == "__main__":
    unittest.main()
