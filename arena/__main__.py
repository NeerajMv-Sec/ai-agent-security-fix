from arena.server import main
import sys

main(open_browser="--no-browser" not in sys.argv)
