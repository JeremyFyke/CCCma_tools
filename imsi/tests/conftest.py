def pytest_addoption(parser):
    parser.addoption(
        '--target-repo',
        action='store',
        default='git@gitlab.science.gc.ca:CanESM/CanESM5',
        help='Git repository that contains configs to test with.'
    )
    parser.addoption(
        '--target-branch',
        action='store',
        default='imsi-integration',
        help='Branch in git repository to test with.'
    )
