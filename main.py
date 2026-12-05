from game.engine.app import App
from game.intro_scene import IntroScene
from game.menu_scene import MenuScene


if __name__ == "__main__":
    App().run(lambda app: IntroScene(app, next_scene=MenuScene))
