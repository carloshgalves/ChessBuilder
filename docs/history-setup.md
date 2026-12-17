# Ready historical library

On startup a background worker installs local event snapshots from `chessbuilder/event_seeds`, including world title events. It checks the manifest and SQLite database and skips a matching published snapshot. The worker revisits the event catalog every 15 minutes. See `history_setup.provision_events` and `event_seed.install`.

Individual champion career collections use PGN Mentor over the network. Progress is recorded in SQLite. Pending and failed collections are tried again at startup. Set `CHESSBUILDER_AUTO_HISTORY=0` to disable automatic provisioning of both sources, including installation of bundled events. Stockfish runs separately.

A game can belong to multiple collections without duplicating its stored analysis. Custom local PGN import remains in Other collections. Historical review does not expose the PGN export button.
