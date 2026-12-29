"""Acquire the data archive from its pinned distribution and use only log bytes."""
from secondary_assets import get
from lo_prepare import run
if __name__=='__main__':
    get('lo')
    run()
