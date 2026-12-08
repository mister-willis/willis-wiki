"""Open in Thonny and Run. Uses the pygame installed with Pygame Turbo."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import math
import os
from pathlib import Path
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame
from tournament import GameSession, Library, Result, StudentError

W, H = 1280, 800
BG = '#101b2d'
PANEL = '#1d2c43'
TEXT = '#f4f7ff'
MUTED = '#b6c6db'
ACCENT = '#70e2ce'
RED = '#ff626b'
YELLOW = '#ffda55'


class TournamentUI:
    def __init__(self, paths=None, timeout=5):
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption('Connect4 • Classroom tournament')
        self.window = pygame.display.set_mode((W, H), pygame.RESIZABLE)
        self.canvas = pygame.Surface((W, H))
        self.fonts = {}
        self.paths = list(paths or [None, None])
        self.timeout = timeout
        self.players = []
        self.session = None
        self.names = ['Player 1', 'Player 2']
        self.scores = [0, 0]
        self.ties = self.contests = 0
        self.screen = 'setup'
        self.future = None
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.buttons = []
        self.fullscreen = False
        self.running = True
        self.confirm = None
        self.last_click = 0
        self.message = 'Choose the two student Python files to begin.'
        self.folder = Path(__file__).resolve().parent
        self.page = 0
        self.selecting = None
        self.entries = []
        self.viewport = pygame.Rect(0, 0, W, H)

    def text(self, text, x, y, size=26, color=TEXT, max_width=None):
        text = str(text)
        font = self.fonts.setdefault(size, pygame.font.SysFont('Arial', size))
        if max_width:
            while text and font.size(text)[0] > max_width:
                text = text[:-2].rstrip('…') + '…'
        surface = font.render(text, True, color)
        self.canvas.blit(surface, (x, y))
        return surface.get_width()

    def paragraph(self, text, x, y, width, size=28, max_lines=6, color=TEXT):
        font = self.fonts.setdefault(size, pygame.font.SysFont('Arial', size))
        words = str(text).split()
        lines = []
        while words and len(lines) < max_lines:
            line = words.pop(0)
            while words and font.size(line + ' ' + words[0])[0] <= width:
                line += ' ' + words.pop(0)
            lines.append(line)
        if words:
            lines[-1] += '…'
        for i, line in enumerate(lines):
            self.text(line, x, y + i * (size + 10), size, color, width)

    def button(self, label, rect, action, enabled=True, primary=False):
        rect = pygame.Rect(rect)
        color = ACCENT if primary and enabled else ('#334964' if enabled else '#273347')
        pygame.draw.rect(self.canvas, color, rect, border_radius=12)
        size = 26
        font = self.fonts.setdefault(size, pygame.font.SysFont('Arial', size))
        label_width = min(font.size(label)[0], rect.width - 24)
        self.text(label, rect.centerx - label_width // 2, rect.centery - 16, size,
                  BG if primary and enabled else (TEXT if enabled else '#8190a4'), rect.width - 24)
        if enabled:
            self.buttons.append((rect, action))

    def submit(self, function):
        if self.future is None:
            self.future = self.executor.submit(function)

    def close_players(self):
        for player in self.players:
            if player is not None:
                player.close()
        self.players = []

    def load_game(self):
        self.close_players()
        order = (0, 1)
        errors = []
        for i in order:
            try:
                self.players.append(Library(self.paths[i], self.timeout))
                self.names[i] = self.players[-1].name
                errors.append(None)
            except StudentError as exc:
                self.players.append(None)
                errors.append(str(exc))
        self.session = GameSession(self.players)
        if any(errors):
            self.session.result = Result(None if all(errors) else (1 if errors[0] else 0),
                                         'no contest' if all(errors) else 'win',
                                         '; '.join(f'{self.paths[order[i]].name}: {e}' for i, e in enumerate(errors) if e))
            self.session.stage = 'finished'
        self.screen = 'game'

    def start(self):
        self.scores = [0, 0]
        self.ties = self.contests = 0
        self.screen = 'loading'
        self.submit(self.load_game)

    def poll(self):
        if self.future is not None and self.future.done():
            future, self.future = self.future, None
            try:
                future.result()
                if self.session and self.session.result and self.screen == 'game':
                    result = self.session.result
                    if result.winner is not None:
                        original = result.winner
                        self.scores[original] += 1
                    elif result.kind == 'tie':
                        self.ties += 1
                    else:
                        self.contests += 1
                    self.screen = 'result'
            except Exception as exc:
                self.message = f'Runner error: {type(exc).__name__}: {exc}'
                self.screen = 'error'

    def reset(self):
        self.close_players()
        self.session = None
        self.screen = 'setup'
        self.message = 'Choose the two student Python files to begin.'

    def browse(self, index):
        self.selecting = index
        if self.paths[index]:
            self.folder = self.paths[index].parent
        self.page = 0
        self.read_folder()

    def read_folder(self):
        try:
            self.entries = sorted((p for p in self.folder.iterdir()
                                   if not p.name.startswith('.') and (p.is_dir() or p.suffix == '.py')),
                                  key=lambda p: (not p.is_dir(), p.name.lower()))
            self.message = ''
        except OSError as exc:
            self.entries = []
            self.message = str(exc)

    def choose(self, path):
        if path.is_dir():
            self.folder = path
            self.page = 0
            self.read_folder()
        else:
            self.paths[self.selecting] = path.resolve()
            self.names[self.selecting] = path.stem
            self.selecting = None
            self.message = 'Files selected. Clear the physical board before starting.'

    def change_page(self, delta):
        self.page += delta

    def render_browser(self):
        self.text(f'Choose Player {self.selecting + 1} library', 48, 100, 38)
        self.text(str(self.folder), 48, 160, 24, MUTED, 1170)
        self.button('Parent folder', (48, 205, 220, 48), lambda: self.choose(self.folder.parent))
        self.button('Home', (284, 205, 150, 48), lambda: self.choose(Path.home()))
        self.button('Cancel', (1040, 205, 190, 48), lambda: setattr(self, 'selecting', None))
        for i, path in enumerate(self.entries[self.page*7:(self.page+1)*7]):
            self.button(('[Folder] ' if path.is_dir() else '') + path.name,
                        (48, 273+i*57, 1184, 47), lambda p=path: self.choose(p))
        self.button('Previous', (48, 700, 180, 52), lambda: self.change_page(-1), self.page > 0)
        self.button('Next', (246, 700, 180, 52), lambda: self.change_page(1), (self.page+1)*7 < len(self.entries))
        self.text(f'Page {self.page+1}', 460, 714, 24, MUTED)
        if not self.entries:
            self.paragraph(self.message or 'No Python files or folders here.', 48, 300, 1100)

    def action_label(self):
        if self.screen == 'result':
            return 'Choose next pairing'
        if not self.session:
            return 'Loading libraries…'
        return {'request': 'Ask for next move', 'review': 'Check proposed move',
                'place': 'Piece placed — confirm', 'mover_check': 'Check mover’s result',
                'opponent_check': 'Check opponent’s result'}.get(self.session.stage, 'Continue')

    def advance(self):
        if self.future is not None:
            return
        if self.screen == 'result':
            self.reset()
        elif self.screen == 'game':
            self.submit(self.session.advance)

    def next_call(self):
        """Describe the next student-library call, including placement pauses."""
        if self.screen == 'loading':
            return "After import: call each player's", 'get_name()'
        if self.screen != 'game' or not self.session:
            return None
        stage = self.session.stage
        if stage == 'finished':
            return None
        caller = self.session.mover
        if stage in ('review', 'opponent_check'):
            caller = 1 - caller
        original = caller
        signature = {
            'request': 'make_move(piece, state)',
            'review': 'check_move(piece, column, state)',
            'place': 'check_win(state)',
            'mover_check': 'check_win(state)',
            'opponent_check': 'check_win(state)',
        }[stage]
        prefix = 'After placement: call' if stage == 'place' else ('Calling' if self.future else 'Next: call')
        return f"{prefix} {self.names[original]}'s", signature

    def draw_board(self):
        x, y, cell = 48, 240, 80
        state = self.session.state if self.session else [['-']*7 for _ in range(6)]
        pending = self.session.move if self.session and self.session.stage in ('review','place') else None
        pygame.draw.rect(self.canvas, '#2865c7', (x, y, 560, 480), border_radius=18)
        for c in range(7):
            if c == pending:
                pygame.draw.rect(self.canvas, '#417edc', (x+c*cell+3,y,74,480), border_radius=12)
                pygame.draw.circle(self.canvas, ACCENT, (x+c*cell+40, y-31), 24, 3)
            self.text(str(c), x+c*cell+31, y-51, 34)
        for r in range(6):
            for c in range(7):
                center = (x+c*cell+40, y+r*cell+40)
                value = state[r][c]
                pygame.draw.circle(self.canvas, {'R':RED,'Y':YELLOW,'-':BG}[value], center, 31)
                if value != '-':
                    self.text(value, center[0]-10, center[1]-17, 26, BG)
        # Mark actual four-in-a-row patterns, including when the opponent
        # wins the tournament result by catching a missed board win.
        winning = set()
        for r in range(6):
            for c in range(7):
                if state[r][c] == '-':
                    continue
                for dr, dc in ((0,1),(1,0),(1,1),(1,-1)):
                    cells = [(r+i*dr,c+i*dc) for i in range(4)]
                    if all(0<=rr<6 and 0<=cc<7 and state[rr][cc]==state[r][c] for rr,cc in cells):
                        winning.update(cells)
        for r,c in winning:
            pygame.draw.circle(self.canvas, TEXT, (x+c*cell+40,y+r*cell+40), 34, 4)
        if self.session and self.session.stage == 'place'  and type(pending) is int and 0 <= pending < 7:
            r = next(r for r in range(5,-1,-1) if state[r][pending]=='-')
            pygame.draw.circle(self.canvas, ACCENT, (x+pending*cell+40,y+r*cell+40), 31, 4)
        self.text('Solid pieces = confirmed on the classroom board', 48, 741, 22, MUTED)

    def render(self):
        self.buttons = []
        self.canvas.fill(BG)
        self.text('CONNECT4', 48, 26, 38)
        self.text('CLASSROOM TOURNAMENT', 282, 39, 20, MUTED)
        self.button('Windowed' if self.fullscreen else 'Full screen', (1030,24,202,48), self.toggle_fullscreen)
        if self.selecting is not None:
            self.render_browser()
            return
        if self.screen == 'setup':
            self.text('Set up a match', 48, 122, 48)
            self.paragraph(self.message, 48, 190, 1120, 28)
            for i in range(2):
                y = 310+i*130
                pygame.draw.rect(self.canvas, PANEL, (48,y,1184,110), border_radius=18)
                self.text('Player 1 — RED — moves first' if i == 0 else 'Player 2 — YELLOW — moves second', 72,y+16,30)
                self.text(str(self.paths[i]) if self.paths[i] else 'No file selected',72,y+61,24,MUTED,850)
                self.button('Choose .py file', (964,y+27,240,56), lambda i=i:self.browse(i))
            self.text('One game • first selected file plays RED and moves first',48,605,26,MUTED)
            self.button('Board cleared — start match', (48,674,600,70), self.start, all(self.paths), True)
        else:
            order = (0,1)
            for color, original in enumerate(order):
                x = 48+color*608
                pygame.draw.rect(self.canvas,PANEL,(x,96,576,88),border_radius=16)
                pygame.draw.circle(self.canvas, RED if color==0 else YELLOW,(x+34,140),16)
                if self.screen=='game' and self.session and color==self.session.mover:
                    pygame.draw.rect(self.canvas,ACCENT,(x,96,576,88),width=3,border_radius=16)
                self.text(self.names[original],x+66,105,34,TEXT,390)
                self.text(('RED' if color==0 else 'YELLOW')+f'   •   {self.scores[original]} win(s)',x+66,148,21,MUTED)
            self.draw_board()
            pygame.draw.rect(self.canvas,PANEL,(652,208,580,512),border_radius=18)
            self.text('SINGLE GAME',680,232,24,ACCENT)
            if self.screen == 'loading':
                title,detail='Loading libraries…','The next game begins on an empty board.'
            elif self.screen == 'error':
                title,detail='Runner error',self.message
            elif self.screen == 'result':
                result=self.session.result
                title = 'Game tied' if result.kind=='tie' else 'No contest'
                if result.winner is not None:
                    title=f'{self.names[order[result.winner]]} wins!'
                detail=result.reason
            else:
                title = {'request':f'Turn {self.session.turn+1}: {self.names[order[self.session.mover]]}', 'review':'Move proposed',
                         'place':f'Place in column {self.session.move}', 'mover_check':'Piece confirmed',
                         'opponent_check':'Opponent’s review','finished':'Game complete'}[self.session.stage]
                detail=self.session.message
            self.text(title,680,283,40,TEXT,520)
            upcoming = self.next_call()
            self.paragraph(detail,680,352,520,29,4 if upcoming else 6)
            if upcoming:
                owner, signature = upcoming
                self.text(owner,680,525,24,ACCENT,520)
                code_font = self.fonts.setdefault('signature', pygame.font.SysFont('Menlo', 25))
                code = code_font.render(signature, True, TEXT)
                if code.get_width() > 520:
                    code = pygame.transform.smoothscale(code, (520, code.get_height()))
                self.canvas.blit(code, (680,561))
            if self.screen=='result':
                self.text(f'Ties: {self.ties}  •  No contests: {self.contests}',680,575,23,MUTED)
            label='Working…' if self.future else self.action_label()
            self.button(label,(680,630,524,64),self.advance,self.future is None and self.screen in ('game','result'),True)
            self.button('End match / new pairing',(652,738,365,44),lambda:setattr(self,'confirm','reset'), self.future is None)
        if self.confirm:
            overlay=pygame.Surface((W,H),pygame.SRCALPHA);overlay.fill((0,0,0,195));self.canvas.blit(overlay,(0,0))
            pygame.draw.rect(self.canvas,PANEL,(260,230,760,300),border_radius=20)
            self.buttons=[]
            self.text('End this match?',290,265,38)
            self.paragraph('The current board and match scores will be cleared.',290,325,700,27,3)
            self.button('Cancel',(290,445,220,58),lambda:setattr(self,'confirm',None))
            self.button('End match',(550,445,435,58),self.confirm_action,True,True)

    def confirm_action(self):
        self.confirm = None
        self.reset()

    def toggle_fullscreen(self):
        self.fullscreen=not self.fullscreen
        self.window=pygame.display.set_mode((0,0) if self.fullscreen else (W,H),pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE)

    def present(self):
        ww,wh=self.window.get_size();scale=min(ww/W,wh/H)
        size=(max(1,int(W*scale)),max(1,int(H*scale)))
        self.viewport=pygame.Rect((ww-size[0])//2,(wh-size[1])//2,*size)
        self.window.fill(BG)
        self.window.blit(pygame.transform.smoothscale(self.canvas,size),self.viewport)
        pygame.display.flip()

    def click(self,pos):
        if time.monotonic()-self.last_click < .4 or not self.viewport.collidepoint(pos): return
        self.last_click=time.monotonic()
        point=((pos[0]-self.viewport.x)*W/self.viewport.width,(pos[1]-self.viewport.y)*H/self.viewport.height)
        for rect,action in self.buttons:
            if rect.collidepoint(point):
                action()
                break

    def run(self):
        clock=pygame.time.Clock()
        try:
            while self.running:
                self.poll()
                for event in pygame.event.get():
                    if event.type==pygame.QUIT: self.running=False
                    elif event.type==pygame.MOUSEBUTTONUP and event.button==1: self.click(event.pos)
                    elif event.type==pygame.KEYDOWN and event.key==pygame.K_F11: self.toggle_fullscreen()
                    elif event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE:
                        if self.confirm: self.confirm=None
                        elif self.selecting is not None: self.selecting=None
                        elif self.fullscreen: self.toggle_fullscreen()
                self.render();self.present();clock.tick(30)
        finally:
            # At most one call is outstanding, bounded by the library timeout.
            pygame.display.quit()
            self.executor.shutdown(wait=True)
            self.close_players()
            pygame.quit()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('players',nargs='*',type=Path)
    parser.add_argument('--timeout',type=float,default=5)
    args=parser.parse_args()
    if len(args.players) not in (0,2): parser.error('Provide either no files or two student .py files')
    if not math.isfinite(args.timeout) or args.timeout<=0: parser.error('Timeout must be positive and finite')
    for path in args.players:
        if not path.is_file() or path.suffix!='.py': parser.error(f'Not a Python file: {path}')
    TournamentUI([p.resolve() for p in args.players] or None,args.timeout).run()


if __name__=='__main__':
    main()
