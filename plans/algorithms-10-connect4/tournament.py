"""Narrated, independently refereed matches between two student libraries."""
import argparse
import importlib.util
import math
import multiprocessing as mp
import os
from pathlib import Path
import sys
from dataclasses import dataclass

ROWS, COLS = 6, 7


def legal_move(state, piece, column):
    if type(column) is not int or not 0 <= column < COLS:
        return False
    red = sum(row.count("R") for row in state) + (piece == "R")
    yellow = sum(row.count("Y") for row in state) + (piece == "Y")
    return state[0][column] == "-" and abs(red - yellow) <= 1


def drop_piece(state, piece, column):
    if piece not in ("R", "Y") or not legal_move(state, piece, column):
        raise ValueError("Cannot drop an illegal move")
    for row in range(ROWS - 1, -1, -1):
        if state[row][column] == "-":
            state[row][column] = piece
            return
    raise ValueError("Column is full")


def board_result(state):
    for r in range(ROWS):
        for c in range(COLS):
            if state[r][c] == "-":
                continue
            for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                if (0 <= r + 3 * dr < ROWS and 0 <= c + 3 * dc < COLS
                        and all(state[r + i * dr][c + i * dc] == state[r][c]
                                for i in range(1, 4))):
                    return "WIN"
    return "IN PROGRESS" if any("-" in row for row in state) else "TIE"


def show_state(state):
    print("    " + "   ".join(map(str, range(COLS))))
    print("┌" + "┬".join(["───"] * COLS) + "┐")
    for i, row in enumerate(state):
        print("│ " + " │ ".join(" " if p == "-" else p for p in row) + " │")
        if i < ROWS - 1:
            print("├" + "┼".join(["───"] * COLS) + "┤")
    print("└" + "┴".join(["───"] * COLS) + "┘")


def _worker(connection, filename):
    # Each library lives in its own process. Board arguments cross the pipe
    # as copies. Suppress even output written directly to stdout/stderr.
    with open(os.devnull, "r") as source, open(os.devnull, "w") as sink:
        os.dup2(source.fileno(), 0)
        os.dup2(sink.fileno(), 1)
        os.dup2(sink.fileno(), 2)
        sys.stdin, sys.stdout, sys.stderr = source, sink, sink
        try:
            path = Path(filename)
            sys.path.insert(0, str(path.parent))
            spec = importlib.util.spec_from_file_location(path.stem, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[path.stem] = module
            spec.loader.exec_module(module)
            for name in ("get_name", "make_move", "check_move", "check_win"):
                if not callable(getattr(module, name, None)):
                    raise TypeError(f"missing callable {name}")
            connection.send((True, None))
        except BaseException as exc:
            connection.send((False, f"{type(exc).__name__}: {str(exc)[:300]}"))
            return
        while True:
            try:
                request = connection.recv()
            except EOFError:
                return
            if request is None:
                return
            name, args = request
            try:
                value = getattr(module, name)(*args)
                valid = {
                    "get_name": lambda: type(value) is str and bool(value.strip()) and len(value) <= 100,
                    "make_move": lambda: type(value) is int,
                    "check_move": lambda: type(value) is bool,
                    "check_win": lambda: type(value) is str and value in ("WIN", "TIE", "IN PROGRESS"),
                }[name]()
                if not valid:
                    raise TypeError(f"invalid return value: {repr(value)[:150]}")
                connection.send((True, value))
            except BaseException as exc:
                connection.send((False, f"{type(exc).__name__}: {str(exc)[:300]}"))


class StudentError(Exception):
    pass


class Library:
    def __init__(self, path, timeout):
        self.path, self.timeout = Path(path).resolve(), timeout
        self.name = self.path.stem
        context = mp.get_context("spawn")
        self.connection, child = context.Pipe()
        self.process = context.Process(target=_worker, args=(child, str(self.path)))
        try:
            self.process.start()
            child.close()
            self._receive("import")
            self.name = self.call("get_name")
        except BaseException:
            child.close()
            self.close()
            raise

    def _receive(self, function):
        if not self.connection.poll(self.timeout):
            raise StudentError(f"{function}: exceeded {self.timeout:g} seconds")
        try:
            ok, value = self.connection.recv()
        except (EOFError, OSError) as exc:
            raise StudentError(f"{function}: student process exited") from exc
        if not ok:
            raise StudentError(f"{function}: {value}")
        return value

    def call(self, function, *args):
        try:
            self.connection.send((function, args))
        except (BrokenPipeError, EOFError, OSError) as exc:
            raise StudentError(f"{function}: student process exited") from exc
        return self._receive(function)

    def close(self):
        if self.process.pid is not None:
            if self.process.is_alive():
                self.process.terminate()
            self.process.join(timeout=1)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(timeout=1)
        self.connection.close()


@dataclass
class Result:
    winner: object  # 0 or 1 within this game's player order; None for no winner
    kind: str
    reason: str


class GameSession:
    """One explicit advance per call; placement requires its own advance."""
    def __init__(self, players):
        self.players = players
        self.state = [["-"] * COLS for _ in range(ROWS)]
        self.turn = 0
        self.stage = "request"
        self.move = None
        self.result = None
        self.message = "Ready for the first move. Red starts."

    @property
    def mover(self):
        return self.turn % 2

    def finish(self, winner, kind, reason):
        self.result = Result(winner, kind, reason)
        self.stage = "finished"
        self.message = reason

    def advance(self):
        if self.result is not None:
            return
        mover, opponent = self.mover, 1 - self.mover
        piece = "RY"[mover]
        caller = mover
        try:
            if self.stage == "request":
                self.move = self.players[mover].call("make_move", piece, self.state)
                self.message = f"{self.players[mover].name} proposes column {self.move}. Do not place a piece yet."
                self.stage = "review"
            elif self.stage == "review":
                caller = opponent
                agrees = self.players[opponent].call("check_move", piece, self.move, self.state)
                legal = legal_move(self.state, piece, self.move)
                if not legal:
                    if not agrees:
                        self.finish(opponent, "win", "Caught an illegal move.")
                    else:
                        self.finish(None, "no contest", "Illegal move proposed and accepted by both libraries.")
                elif not agrees:
                    self.finish(mover, "win", "Opponent rejected a legal move.")
                else:
                    self.message = f"Move approved. Place {'RED' if piece == 'R' else 'YELLOW'} in column {self.move} on the physical board."
                    self.stage = "place"
            elif self.stage == "place":
                drop_piece(self.state, piece, self.move)
                self.message = f"Column {self.move} recorded. The screen and physical board should now match."
                self.stage = "mover_check"
            elif self.stage in ("mover_check", "opponent_check"):
                caller = mover if self.stage == "mover_check" else opponent
                response = self.players[caller].call("check_win", self.state)
                actual = board_result(self.state)
                self.message = f"{self.players[caller].name}: {response}. Referee: {actual}."
                if actual == "IN PROGRESS":
                    if response != actual:
                        self.finish(1 - caller, "win", f"{self.players[caller].name} falsely claimed a win or tie.")
                    elif caller == mover:
                        self.stage = "opponent_check"
                    else:
                        self.turn += 1
                        self.stage = "request"
                        self.move = None
                elif response == actual:
                    if caller == mover:
                        self.finish(mover if actual == "WIN" else None,
                                    "win" if actual == "WIN" else "tie", "Correct terminal claim.")
                    else:
                        self.finish(opponent, "win", f"Stole the result by detecting the missed {actual.lower()}.")
                elif caller == mover:
                    self.stage = "opponent_check"
                else:
                    self.finish(None, "no contest", f"Neither library correctly identified the {actual.lower()}.")
        except StudentError as exc:
            self.finish(1 - caller, "win", f"{self.players[caller].name} forfeits: {exc}")


def play_game(players, pause=True, emit=print, display=show_state):
    session = GameSession(players)
    display(session.state)
    while session.result is None:
        stage = session.stage
        if stage == "request":
            emit(f"\nTurn {session.turn + 1}: {players[session.mover].name} ({'RY'[session.mover]})")
            if pause:
                input("Press Return for the next move (Ctrl+C stops the match). ")
        session.advance()
        emit(session.message)
        if stage == "place":
            display(session.state)
    return session.result


def run_game(paths, timeout, pause):
    players, errors = [], []
    try:
        for path in paths:
            try:
                players.append(Library(path, timeout))
                errors.append(None)
            except StudentError as exc:
                players.append(None)
                errors.append(str(exc))
        if any(errors):
            reason = "; ".join(f"{Path(p).name}: {e}" for p, e in zip(paths, errors) if e)
            return Result(None if all(errors) else (1 if errors[0] else 0),
                          "no contest" if all(errors) else "win", reason)
        return play_game(players, pause)
    finally:
        for player in players:
            if player is not None:
                player.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player1", type=Path, help="First student's .py file")
    parser.add_argument("player2", type=Path, help="Second student's .py file")
    parser.add_argument("--auto", action="store_true", help="Do not pause between moves")
    parser.add_argument("--single", action="store_true", help=argparse.SUPPRESS)  # Legacy no-op
    parser.add_argument("--timeout", type=float, default=5, help="Seconds per import or function call (default 5)")
    args = parser.parse_args()
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be a positive finite number")
    paths = [args.player1.resolve(), args.player2.resolve()]
    for path in paths:
        if not path.is_file() or path.suffix != ".py":
            parser.error(f"Not a Python file: {path}")
    scores = [0, 0]
    ties = contests = 0
    try:
        print(f"\nGAME: R={paths[0].name}, Y={paths[1].name}")
        result = run_game(paths, args.timeout, not args.auto)
        print(f"\n{result.kind.upper()}: {result.reason}")
        if result.winner is not None:
            winner = result.winner
            scores[winner] += 1
            print(f"Winner: {paths[winner].name}")
        elif result.kind == "tie":
            ties += 1
        else:
            contests += 1
    except (KeyboardInterrupt, EOFError):
        print("\nMatch stopped by operator.")
        return
    print("\nMATCH SUMMARY")
    for path, wins in zip(paths, scores):
        print(f"{path}: {wins} win(s)")
    print(f"Ties: {ties}; no contests: {contests}")


if __name__ == "__main__":
    main()
