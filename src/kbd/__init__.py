class NotConnected(Exception):
    # The USB host does not accept key reports (unplugged, not enumerated,
    # suspended).
    pass
