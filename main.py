import sys

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] in ('--verify-package', '--test-receiver', '--smoke-test'):
        from sparring.verify import main
        main()
    else:
        from sparring.app import main
        main()
