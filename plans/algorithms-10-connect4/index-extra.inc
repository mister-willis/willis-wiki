## Run a Connect4 tournament

Both versions play **one game**. The first student file is **Player 1 (red)**
and moves first; the second is **Player 2 (yellow)**.

### Textual version — command line

1. Download `tournament.py` above and place it in the same folder as the two
   student `.py` files.
2. Open Terminal in that folder and run the command below, replacing
   `sebastian.py` and `robbie.py` with the student filenames in the desired
   starting order:

    ```sh
    python3 tournament.py sebastian.py robbie.py
    ```

3. Press ++return++ to advance each move. Add `--auto` to run without pauses.
   Press **Ctrl+C** to stop.

### Graphical version — Pygame

1. Download **both** `tournament_ui.py` and `tournament.py` above and keep them
   in the **same folder**. The graphical version uses the textual file's
   tournament engine.
2. Open `tournament_ui.py` in Thonny and click *Run*. Use the Python environment
   with Pygame installed (the Pygame dependency included with Pygame Turbo).
   You can also launch it directly from Terminal:

    ```sh
    python3 tournament_ui.py
    ```

3. Use *Choose .py file* to select each student's library. Player 1's file
   moves first. Clear the physical board, then click *Board cleared — start match*.
4. Advance with the on-screen buttons. After a move is approved, place the
   physical piece in the indicated column, then click *Piece placed — confirm*
   to update the digital board. Click *Full screen* for projection.
