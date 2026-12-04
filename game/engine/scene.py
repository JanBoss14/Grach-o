class Scene:
    """Bazowa scena. `app` daje dostęp do app.state, app.bus, app.input."""

    def __init__(self, app):
        self.app = app

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface) -> None:
        pass
