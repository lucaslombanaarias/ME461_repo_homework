"""Scene stack.  The active scene alone decides what the 4 buttons mean.

A scene lives on a stack.  Pushing a minigame on top of the dialogue pauses
the dialogue; when the minigame pops with a result the dialogue's resume()
gets it and picks the next story node.  Only the top scene receives buttons,
draws, and produces the LED frame.
"""


class Scene:
    manager = None      # set by SceneManager while the scene is on the stack

    def enter(self, state):
        """Called once when the scene is pushed.  state is the GameState."""

    def exit(self):
        """Called when the scene is popped or replaced."""

    def resume(self, result):
        """Called when a scene pushed on top of this one pops with a result."""

    def on_button(self, k):
        """Physical button k (1..4) was just pressed."""

    def update(self, dt):
        """dt is seconds since the last frame."""

    def draw(self, screen):
        pass

    def led_frame(self):
        """16-bit LED word for this frame."""
        return 0


class SceneManager:
    def __init__(self, state):
        self.state = state
        self.stack = []
        self.held = [False] * 4     # button levels, refreshed by the main loop
        self.quit_requested = False

    @property
    def current(self):
        return self.stack[-1] if self.stack else None

    def push(self, scene):
        scene.manager = self
        self.stack.append(scene)
        scene.enter(self.state)

    def pop(self, result=None):
        scene = self.stack.pop()
        scene.exit()
        scene.manager = None
        if self.stack:
            self.stack[-1].resume(result)
        return scene

    def replace(self, scene):
        if self.stack:
            old = self.stack.pop()
            old.exit()
            old.manager = None
        self.push(scene)

    def quit(self):
        self.quit_requested = True

    # The main loop only ever talks to the top scene through these.
    def on_button(self, k):
        if self.current:
            self.current.on_button(k)

    def update(self, dt):
        if self.current:
            self.current.update(dt)

    def draw(self, screen):
        if self.current:
            self.current.draw(screen)

    def led_frame(self):
        return self.current.led_frame() & 0xFFFF if self.current else 0
