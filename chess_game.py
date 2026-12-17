# Two-player chess in Pygame, organised into classes.
#
#   Piece    - one chess piece: what it is, its colour, where it stands, whether it has moved
#   Board    - all the pieces plus the chess rules (legal moves, attacks, castling, en passant)
#   Assets   - loads the piece images and fonts once
#   Renderer - draws the board, pieces and panels on screen
#   Game     - whose turn it is, what is selected, mouse/keyboard handling and the main loop
#
# Features: normal moves and captures, check highlight, castling, en passant,
# pawn promotion, forfeit, and restart with ENTER. A game ends when a king is captured.

import os
from dataclasses import dataclass

import pygame

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1000, 900
SQUARE = 100  # every square is 100 x 100 pixels
FPS = 60
IMAGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'images')

BACK_RANK = ['rook', 'knight', 'bishop', 'king', 'queen', 'bishop', 'knight', 'rook']
PIECE_KINDS = ['pawn', 'queen', 'king', 'knight', 'rook', 'bishop']
PROMOTION_CHOICES = ['bishop', 'knight', 'rook', 'queen']  # shown top to bottom in the side panel
FORFEIT_SQUARES = [(8, 8), (9, 8)]

ROOK_DIRECTIONS = [(0, 1), (0, -1), (1, 0), (-1, 0)]
BISHOP_DIRECTIONS = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
KING_STEPS = ROOK_DIRECTIONS + BISHOP_DIRECTIONS
KNIGHT_STEPS = [(1, 2), (1, -2), (2, 1), (2, -1), (-1, 2), (-1, -2), (-2, 1), (-2, -1)]


def opponent(color):
    return 'black' if color == 'white' else 'white'


# ---------------------------------------------------------------------------
# Model: pieces and rules
# ---------------------------------------------------------------------------
@dataclass(eq=False)  # eq=False: two pieces are only "equal" if they are the same object
class Piece:
    kind: str          # 'pawn', 'rook', 'knight', 'bishop', 'queen' or 'king'
    color: str         # 'white' or 'black'
    pos: tuple         # (column, row), both 0-7
    has_moved: bool = False

    @property
    def forward(self):
        """Direction this colour's pawns move along the rows."""
        return 1 if self.color == 'white' else -1


class Board:
    def __init__(self):
        self.pieces = []
        for x, kind in enumerate(BACK_RANK):
            self.pieces.append(Piece(kind, 'white', (x, 0)))
            self.pieces.append(Piece('pawn', 'white', (x, 1)))
            self.pieces.append(Piece(kind, 'black', (x, 7)))
            self.pieces.append(Piece('pawn', 'black', (x, 6)))
        # After a pawn moves two squares: (square it skipped over, that pawn). Otherwise None.
        self.en_passant = None

    # --- looking things up -------------------------------------------------
    @staticmethod
    def on_board(pos):
        return 0 <= pos[0] <= 7 and 0 <= pos[1] <= 7

    def piece_at(self, pos):
        for piece in self.pieces:
            if piece.pos == pos:
                return piece
        return None

    def pieces_of(self, color):
        return [p for p in self.pieces if p.color == color]

    def king(self, color):
        for piece in self.pieces_of(color):
            if piece.kind == 'king':
                return piece
        return None

    # --- moves -------------------------------------------------------------
    def moves_for(self, piece):
        """Squares the piece can move to (castling is handled separately)."""
        if piece.kind == 'pawn':
            return self._pawn_moves(piece)
        if piece.kind == 'knight':
            return self._step_moves(piece, KNIGHT_STEPS)
        if piece.kind == 'king':
            return self._step_moves(piece, KING_STEPS)
        if piece.kind == 'rook':
            return self._slide_moves(piece, ROOK_DIRECTIONS)
        if piece.kind == 'bishop':
            return self._slide_moves(piece, BISHOP_DIRECTIONS)
        if piece.kind == 'queen':
            return self._slide_moves(piece, ROOK_DIRECTIONS + BISHOP_DIRECTIONS)
        return []

    def _step_moves(self, piece, steps):
        """Kings and knights: jump once by each step, onto an empty or enemy square."""
        moves = []
        for dx, dy in steps:
            target = (piece.pos[0] + dx, piece.pos[1] + dy)
            if self.on_board(target):
                occupant = self.piece_at(target)
                if occupant is None or occupant.color != piece.color:
                    moves.append(target)
        return moves

    def _slide_moves(self, piece, directions):
        """Rooks, bishops, queens: slide until blocked; an enemy piece can be captured."""
        moves = []
        for dx, dy in directions:
            x, y = piece.pos
            while True:
                x, y = x + dx, y + dy
                if not self.on_board((x, y)):
                    break
                occupant = self.piece_at((x, y))
                if occupant is None:
                    moves.append((x, y))
                    continue
                if occupant.color != piece.color:
                    moves.append((x, y))
                break
        return moves

    def _pawn_moves(self, piece):
        x, y = piece.pos
        step = piece.forward
        start_row = 1 if piece.color == 'white' else 6
        moves = []
        one_ahead = (x, y + step)
        if self.on_board(one_ahead) and self.piece_at(one_ahead) is None:
            moves.append(one_ahead)
            # two squares only from the start row, and only if the first square is free
            two_ahead = (x, y + 2 * step)
            if y == start_row and self.piece_at(two_ahead) is None:
                moves.append(two_ahead)
        for target in self._pawn_attacks(piece):
            occupant = self.piece_at(target)
            if occupant is not None and occupant.color != piece.color:
                moves.append(target)
            elif self.en_passant and target == self.en_passant[0] \
                    and self.en_passant[1].color != piece.color:
                moves.append(target)
        return moves

    def _pawn_attacks(self, piece):
        x, y = piece.pos
        squares = [(x - 1, y + piece.forward), (x + 1, y + piece.forward)]
        return [s for s in squares if self.on_board(s)]

    def attacked_by(self, color):
        """Every square a piece of this colour could capture on."""
        squares = set()
        for piece in self.pieces_of(color):
            if piece.kind == 'pawn':
                squares.update(self._pawn_attacks(piece))  # pawns attack diagonally only
            else:
                squares.update(self.moves_for(piece))
        return squares

    def in_check(self, color):
        king = self.king(color)
        return king is not None and king.pos in self.attacked_by(opponent(color))

    def castling_moves(self, color):
        """Possible castles as a list of (king target square, rook, rook target square).

        The king and rook must not have moved, the squares between them must be empty,
        the king must not be in check and must not pass through or land on an attacked square.
        """
        king = self.king(color)
        if king is None or king.has_moved or self.in_check(color):
            return []
        attacked = self.attacked_by(opponent(color))
        row = king.pos[1]
        castles = []
        for rook in self.pieces_of(color):
            if rook.kind != 'rook' or rook.has_moved or rook.pos[1] != row:
                continue
            step = 1 if rook.pos[0] > king.pos[0] else -1
            between = [(x, row) for x in range(king.pos[0] + step, rook.pos[0], step)]
            if any(self.piece_at(square) for square in between):
                continue
            king_path = [(king.pos[0] + step, row), (king.pos[0] + 2 * step, row)]
            if any(square in attacked for square in king_path):
                continue
            # the king moves two squares towards the rook; the rook jumps to the square it crossed
            castles.append((king_path[1], rook, king_path[0]))
        return castles

    # --- changing the board -----------------------------------------------
    def move(self, piece, target):
        """Move a piece and return the piece it captured, or None."""
        captured = self.piece_at(target)
        if piece.kind == 'pawn' and captured is None and self.en_passant \
                and target == self.en_passant[0]:
            captured = self.en_passant[1]
        if captured is not None:
            self.pieces.remove(captured)

        self.en_passant = None
        if piece.kind == 'pawn' and abs(target[1] - piece.pos[1]) == 2:
            skipped = (piece.pos[0], piece.pos[1] + piece.forward)
            self.en_passant = (skipped, piece)

        piece.pos = target
        piece.has_moved = True
        return captured

    def castle(self, king, king_target, rook, rook_target):
        king.pos, rook.pos = king_target, rook_target
        king.has_moved = rook.has_moved = True
        self.en_passant = None

    def pawn_to_promote(self):
        """A pawn standing on the far row, or None."""
        for piece in self.pieces:
            last_row = 7 if piece.color == 'white' else 0
            if piece.kind == 'pawn' and piece.pos[1] == last_row:
                return piece
        return None


# ---------------------------------------------------------------------------
# View: images, fonts and drawing
# ---------------------------------------------------------------------------
class Assets:
    def __init__(self):
        self.font = pygame.font.Font('freesansbold.ttf', 20)
        self.medium_font = pygame.font.Font('freesansbold.ttf', 40)
        self.big_font = pygame.font.Font('freesansbold.ttf', 50)
        self.images = {}        # (color, kind) -> image drawn on the board
        self.small_images = {}  # (color, kind) -> image drawn in the captured-pieces panel
        for color in ('white', 'black'):
            for kind in PIECE_KINDS:
                image = pygame.image.load(os.path.join(IMAGE_DIR, f'{color} {kind}.png'))
                size = 65 if kind == 'pawn' else 80
                image = pygame.transform.scale(image, (size, size))
                self.images[(color, kind)] = image
                self.small_images[(color, kind)] = pygame.transform.scale(image, (45, 45))


class Renderer:
    STATUS_TEXT = {
        ('white', False): 'White: Select a Piece to Move!',
        ('white', True): 'White: Select a Destination!',
        ('black', False): 'Black: Select a Piece to Move!',
        ('black', True): 'Black: Select a Destination!',
    }
    HIGHLIGHT = {'white': 'red', 'black': 'blue'}
    CHECK_COLOR = {'white': 'dark red', 'black': 'dark blue'}

    def __init__(self, screen, assets):
        self.screen = screen
        self.assets = assets

    def draw(self, game):
        self.screen.fill('dark gray')
        self.draw_board(game)
        self.draw_pieces(game)
        self.draw_captured(game)
        self.draw_check(game)
        if game.promoting is not None:
            self.draw_promotion(game)
        if game.selected is not None:
            self.draw_valid_moves(game)
            self.draw_castling(game)
        if game.winner:
            self.draw_game_over(game)

    def draw_board(self, game):
        for x in range(8):
            for y in range(8):
                if (x + y) % 2 == 0:
                    pygame.draw.rect(self.screen, 'light gray', [x * SQUARE, y * SQUARE, SQUARE, SQUARE])
        for i in range(9):
            pygame.draw.line(self.screen, 'black', (0, SQUARE * i), (800, SQUARE * i), 2)
            pygame.draw.line(self.screen, 'black', (SQUARE * i, 0), (SQUARE * i, 800), 2)
        # status bar at the bottom and side panel on the right
        pygame.draw.rect(self.screen, 'gray', [0, 800, WIDTH, 100])
        pygame.draw.rect(self.screen, 'gold', [0, 800, WIDTH, 100], 5)
        pygame.draw.rect(self.screen, 'gold', [800, 0, 200, HEIGHT], 5)
        if game.promoting is not None:
            text = 'Select Piece to Promote Pawn'
        else:
            text = self.STATUS_TEXT[(game.turn, game.selected is not None)]
        self.screen.blit(self.assets.big_font.render(text, True, 'black'), (20, 820))
        self.screen.blit(self.assets.medium_font.render('FORFEIT', True, 'black'), (810, 830))

    def draw_pieces(self, game):
        for piece in game.board.pieces:
            x, y = piece.pos[0] * SQUARE, piece.pos[1] * SQUARE
            offset = (22, 30) if piece.kind == 'pawn' else (10, 10)
            self.screen.blit(self.assets.images[(piece.color, piece.kind)], (x + offset[0], y + offset[1]))
            if piece is game.selected:
                pygame.draw.rect(self.screen, self.HIGHLIGHT[piece.color], [x + 1, y + 1, SQUARE, SQUARE], 2)

    def draw_valid_moves(self, game):
        color = self.HIGHLIGHT[game.turn]
        for x, y in game.valid_moves:
            pygame.draw.circle(self.screen, color, (x * SQUARE + 50, y * SQUARE + 50), 5)

    def draw_castling(self, game):
        color = self.HIGHLIGHT[game.turn]
        for king_target, _rook, rook_target in game.castling:
            king_point = (king_target[0] * SQUARE + 50, king_target[1] * SQUARE + 70)
            rook_point = (rook_target[0] * SQUARE + 50, rook_target[1] * SQUARE + 70)
            for point, label in ((king_point, 'king'), (rook_point, 'rook')):
                pygame.draw.circle(self.screen, color, point, 8)
                self.screen.blit(self.assets.font.render(label, True, 'black'), (point[0] - 20, point[1]))
            pygame.draw.line(self.screen, color, king_point, rook_point, 2)

    def draw_captured(self, game):
        # pieces white has captured on the left of the panel, black's captures on the right
        for column_x, captor in ((825, 'white'), (925, 'black')):
            for i, kind in enumerate(game.captured[captor]):
                image = self.assets.small_images[(opponent(captor), kind)]
                self.screen.blit(image, (column_x, 5 + 50 * i))

    def draw_check(self, game):
        """Flash a box around the king of the side to move while it is in check."""
        king = game.board.king(game.turn)
        if king is not None and game.board.in_check(game.turn) and game.counter < 15:
            x, y = king.pos[0] * SQUARE + 1, king.pos[1] * SQUARE + 1
            pygame.draw.rect(self.screen, self.CHECK_COLOR[game.turn], [x, y, SQUARE, SQUARE], 5)

    def draw_promotion(self, game):
        color = game.promoting.color
        pygame.draw.rect(self.screen, 'dark gray', [800, 0, 200, 420])
        for i, kind in enumerate(PROMOTION_CHOICES):
            self.screen.blit(self.assets.images[(color, kind)], (860, 5 + SQUARE * i))
        pygame.draw.rect(self.screen, color, [800, 0, 200, 420], 8)

    def draw_game_over(self, game):
        pygame.draw.rect(self.screen, 'black', [200, 200, 400, 70])
        font = self.assets.font
        self.screen.blit(font.render(f'{game.winner} won the game!', True, 'white'), (210, 210))
        self.screen.blit(font.render('Press ENTER to Restart!', True, 'white'), (210, 240))


# ---------------------------------------------------------------------------
# Controller: game state, input and the main loop
# ---------------------------------------------------------------------------
class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode([WIDTH, HEIGHT])
        pygame.display.set_caption('Two-Player Pygame Chess!')
        self.clock = pygame.time.Clock()
        self.renderer = Renderer(self.screen, Assets())
        self.counter = 0  # cycles 0-30; drives the flashing check box
        self.reset()

    def reset(self):
        self.board = Board()
        self.turn = 'white'
        self.selected = None     # the Piece the player has clicked on
        self.valid_moves = []    # squares the selected piece can move to
        self.castling = []       # castles available when the king is selected
        self.captured = {'white': [], 'black': []}  # kinds of pieces each colour has captured
        self.promoting = None    # pawn waiting for the player to pick its promotion
        self.winner = None

    def run(self):
        running = True
        while running:
            self.clock.tick(FPS)
            self.counter = (self.counter + 1) % 31
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not self.winner:
                    self.handle_click(event.pos)
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN and self.winner:
                    self.reset()
            self.renderer.draw(self)
            pygame.display.flip()
        pygame.quit()

    def handle_click(self, pixel_pos):
        square = (pixel_pos[0] // SQUARE, pixel_pos[1] // SQUARE)
        if square in FORFEIT_SQUARES:
            self.winner = opponent(self.turn)
            return
        if self.promoting is not None:
            self.choose_promotion(square)
            return

        piece = self.board.piece_at(square)
        if piece is not None and piece.color == self.turn:
            self.select(piece)
        elif self.selected is not None:
            if square in self.valid_moves:
                self.move_selected(square)
            else:
                for king_target, rook, rook_target in self.castling:
                    if square == king_target:
                        self.board.castle(self.selected, king_target, rook, rook_target)
                        self.end_turn()
                        break

    def select(self, piece):
        self.selected = piece
        self.valid_moves = self.board.moves_for(piece)
        self.castling = self.board.castling_moves(piece.color) if piece.kind == 'king' else []

    def move_selected(self, square):
        captured = self.board.move(self.selected, square)
        if captured is not None:
            self.captured[self.turn].append(captured.kind)
            if captured.kind == 'king':
                self.winner = self.turn
        self.promoting = self.board.pawn_to_promote()
        if self.promoting is None:
            self.end_turn()
        else:
            self.clear_selection()  # same player must now pick the promotion piece

    def choose_promotion(self, square):
        column, row = square
        if column > 7 and row < len(PROMOTION_CHOICES):
            self.promoting.kind = PROMOTION_CHOICES[row]
            self.promoting = None
            self.end_turn()

    def clear_selection(self):
        self.selected = None
        self.valid_moves = []
        self.castling = []

    def end_turn(self):
        self.clear_selection()
        self.turn = opponent(self.turn)


if __name__ == '__main__':
    Game().run()
