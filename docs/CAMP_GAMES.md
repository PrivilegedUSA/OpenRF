# Camp games — Phase 19C initial implementation

Open Field Toolkit → Media → Camp games. Choose chess or tic-tac-toe. Same-device games alternate turns. Chess uses an original local rules implementation, not a third-party chess engine: legal moves, king safety, castling, en passant, promotion, checkmate and stalemate; bare kings draw. Other dead positions, repetition, 50/75-move rules, chess clocks and draw offers are not adjudicated. A 512-ply bound ends the local session without declaring a winner. No computer opponent.

## Manual peer exchange

1. Agree with your peer using a trusted channel; one player prepares an invitation. Copy the text to an existing **direct** Meshtastic, MeshCore, Reticulum or local messaging conversation. Never use a public or broadcast channel. Defer entertainment traffic during emergencies.
2. The recipient pastes the invitation, explicitly confirms consent and source, then applies it. Return the acceptance by direct message. The inviter applies it before playing. Inviter is White/X, recipient Black/O.
3. Play a move; copy the prepared move to the intended peer. The peer verifies its origin, applies it, and returns the acknowledgment. No radio is accessed by the game module. The UI cannot independently verify a message sender, actual transmission, delivery, or confidentiality. A game ID is not an authentication secret.
4. If an acknowledgment or move is lost, request the numbered move again. Repeated identical moves do not change the board; conflicting or out-of-order moves are rejected. A repeated invitation for a matching recipient game returns acceptance without erasing moves. A received next move implicitly acknowledges the previous local move. Re-send one previous move at a time in order; conflicting histories require manual comparison. There is no automated recovery or full-state sync protocol.
5. Export your own plaintext game save after each state change. Import to resume after restart; the entire bounded move history is replayed rather than trusting a supplied board. Keep each participant's own save, not the other player's. Files are not part of server database backups. Compare histories with the peer before resuming. Clear removes the in-memory game but not exported files.

## Protocol v1

ASCII `ORF1 <24 lowercase hex game ID> I <c|t>` invites; `A` accepts; `M <ply> <move>` submits a move; `K <ply>` acknowledges a move. Chess moves use coordinate notation (`e2e4`, `e7e8q`); tic-tac-toe squares are numbered 1–9 from top left. The 512-move and 80-character bounds are not claims about every transport's message size; check actual radio framing. No message is automatically sent. The manual handoff is an initial interoperability foundation, not integrated mesh gaming.

## Completion gates

Persistent automatic saves, authenticated peer association and transport adapters, direct-only enforcement at the transport layer, deduplicated retry/ack scheduling, resynchronization, emergency traffic prioritization in the scheduler, complete chess adjudication and actual multi-device radio tests remain outstanding. No guest portal changes or new privileges. See [Feature Completion & Integration](FEATURE_COMPLETION_PLAN.md).

## Community invitation coordination (F4)

Use the paired Community portal → Game invitations to privately share a prepared ORF1 invitation with an authorized player and collect consent before importing the code in the recipient game client. The actual board acceptance, moves, acknowledgments, save/resume and recovery are still manual as above. See [Community F4](COMMUNITY.md). The guest browser does not contain the board engine. No radio traffic is automatic.
