import os


def get_or_create_path(*paths):
    """Returns a file/directory path, will create it not yet exists"""
    path = os.path.join(*paths)

    if not os.path.exists(path):
        os.makedirs(path)
    return path
