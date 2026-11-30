import asyncio
import unittest

from streamer_toolbox.connections.websocket.port_look import PortLook


class TestPortLook(unittest.IsolatedAsyncioTestCase):
    async def test_it_sends_nothing_to_the_program(self) -> None:
        heard: list[bytes] = []
        closed = asyncio.Event()

        async def listen(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            heard.append(await reader.read())  # until the other side closes
            writer.close()
            closed.set()

        server = await asyncio.start_server(listen, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        try:
            await PortLook().look(f"ws://127.0.0.1:{port}")
            await asyncio.wait_for(closed.wait(), 2)
        finally:
            server.close()
            server.close_clients()
            await server.wait_closed()
        self.assertEqual(heard, [b""])

    async def test_nothing_listening_is_an_error(self) -> None:
        server = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        server.close()
        await server.wait_closed()
        with self.assertRaises(OSError):
            await PortLook().look(f"ws://127.0.0.1:{port}")


if __name__ == "__main__":
    unittest.main()
