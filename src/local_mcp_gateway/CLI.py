# SPDX-License-Identifier: Apache-2.0
import argparse
import json
import sys
from importlib.metadata import version
from pathlib import Path

from .Gateway import Gateway
from .Logging import Logging
from .Management import Management
from .ManagementServer import ManagementServer
from .Registry import Registry
from .Settings import DataDirectory, Settings
from .TunnelProviders import TunnelProviders


class CLI:
    @classmethod
    def _parser(cls):
        parser = argparse.ArgumentParser(description='Local MCP Gateway')
        parser.add_argument('--version', action='version', version=version('local-mcp-gateway'))
        parser.add_argument('--data-dir', type=Path, default=DataDirectory.default(), dest='dataDir')
        commands = parser.add_subparsers(required=True)

        configure = commands.add_parser('configure')
        configure.add_argument('--public-url', required=True, dest='publicURL')
        configure.add_argument('--port', type=int, default=9000)
        configure.add_argument('--oauth-issuer', dest='oauthIssuer')
        configure.add_argument('--oauth-introspection-url', dest='oauthIntrospectionURL')
        configure.add_argument('--oauth-client-id', dest='oauthClientID')
        configure.add_argument('--oauth-secret-file', dest='oauthSecretFile')
        configure.set_defaults(handler=cls.configure)

        for name, handler in (('register', cls.register), ('update', cls.update)):
            command = commands.add_parser(name)
            command.add_argument('name', help='Stable URL slug; use an empty string for automatic allocation on register')
            command.add_argument('endpoint', help='Loopback HTTP URL or stdio:profile')
            command.add_argument('--display-name', dest='displayName')
            command.add_argument('--upstream-secret-file', dest='upstreamSecretFile')
            if handler == cls.register:
                command.add_argument('--oauth', action='store_true')

            command.set_defaults(handler=handler)

        for name, handler in (('enable', cls.enable), ('disable', cls.disable),
                              ('unregister', cls.unregister), ('token-revoke', cls.revokeToken)):
            command = commands.add_parser(name)
            command.add_argument('name')
            command.set_defaults(handler=handler)

        publish = commands.add_parser('route-publish', help="Forward a path of the service's own API without "
                                                            'the gateway credential')
        publish.add_argument('name')
        publish.add_argument('path', help='Path after the service slug, such as api/signal')
        publish.add_argument('--upstream-path', dest='upstreamPath', help='Service path; defaults to /<path>')
        publish.add_argument('--requests-per-minute', type=int, dest='requestsPerMinute')
        publish.set_defaults(handler=cls.publishRoute)

        unpublish = commands.add_parser('route-unpublish')
        unpublish.add_argument('name')
        unpublish.add_argument('path')
        unpublish.set_defaults(handler=cls.unpublishRoute)

        token = commands.add_parser('token-issue')
        token.add_argument('name')
        token.add_argument('--days', type=int, default=90)
        token.set_defaults(handler=cls.issueToken)
        commands.add_parser('list').set_defaults(handler=cls.list)
        commands.add_parser('start').set_defaults(handler=cls.start)
        manage = commands.add_parser('manage', help='Open or run the local management interface')
        manage.add_argument('--port', type=int, default=ManagementServer.DEFAULT_PORT)
        manage.add_argument('--providers-dir', type=Path, dest='providerDirectory')
        options = manage.add_mutually_exclusive_group()
        options.add_argument('--open', action='store_true', dest='openBrowser')
        options.add_argument('--stop', action='store_true')
        manage.set_defaults(handler=cls.manage)
        providers = commands.add_parser('providers').add_subparsers(required=True)
        for name, handler in (('remove', cls.removeProviders), ('resume', cls.resumeProviders)):
            providerCommand = providers.add_parser(name)
            providerCommand.add_argument('--providers-dir', type=Path, dest='providerDirectory')
            providerCommand.set_defaults(handler=handler)
        service = commands.add_parser('service').add_subparsers(required=True)
        service.add_parser('install').set_defaults(handler=cls.installService)
        service.add_parser('uninstall').set_defaults(handler=cls.uninstallService)

        return parser

    @classmethod
    def configure(cls, args, directory):
        Management(directory).configure(args.publicURL, args.port, args.oauthIssuer,
                                        args.oauthIntrospectionURL, args.oauthClientID, args.oauthSecretFile)
        print('Gateway configured')

    @classmethod
    def _context(cls, directory):
        return Settings.load(directory), Registry(directory)

    @classmethod
    def register(cls, args, directory):
        service = Management(directory).register(args.name, args.endpoint, args.oauth, args.upstreamSecretFile, args.displayName)
        print(json.dumps(service))

    @classmethod
    def update(cls, args, directory):
        service = Management(directory).update(args.name, args.endpoint, args.upstreamSecretFile, args.displayName)
        print(json.dumps(service))

    @classmethod
    def publishRoute(cls, args, directory):
        print(json.dumps(Management(directory).publishRoute(args.name, args.path, args.upstreamPath,
                                                            args.requestsPerMinute)))

    @classmethod
    def unpublishRoute(cls, args, directory):
        print(json.dumps(Management(directory).unpublishRoute(args.name, args.path)))

    @classmethod
    def _setEnabled(cls, args, directory, enabled):
        Registry(directory).setEnabled(args.name, enabled)

    @classmethod
    def enable(cls, args, directory):
        cls._setEnabled(args, directory, True)

    @classmethod
    def disable(cls, args, directory):
        cls._setEnabled(args, directory, False)

    @classmethod
    def unregister(cls, args, directory):
        Registry(directory).unregister(args.name)

    @classmethod
    def issueToken(cls, args, directory):
        print(Registry(directory).issueToken(args.name, args.days))

    @classmethod
    def revokeToken(cls, args, directory):
        Registry(directory).revokeToken(args.name)

    @classmethod
    def list(cls, args, directory):
        print(json.dumps(Management(directory).list()))

    @classmethod
    def start(cls, args, directory):
        Logging.configure(directory.logPath)
        settings, registry = cls._context(directory)
        Gateway(settings, registry).run()

    @classmethod
    def installService(cls, args, directory):
        Management(directory).installService()

    @classmethod
    def uninstallService(cls, args, directory):
        Management(directory).uninstallService()

    @classmethod
    def manage(cls, args, directory):
        Logging.configure(directory.path / 'management.log')
        ManagementServer(directory, args.port, args.providerDirectory).run(openBrowser=args.openBrowser, stop=args.stop)

    @classmethod
    def removeProviders(cls, args, directory):
        TunnelProviders(directory, args.providerDirectory).removeAll()

    @classmethod
    def resumeProviders(cls, args, directory):
        TunnelProviders(directory, args.providerDirectory).resumeAll()

    @classmethod
    def run(cls):
        args = cls._parser().parse_args()
        try:
            args.handler(args, DataDirectory(args.dataDir))
        except (OSError, ValueError, RuntimeError) as error:
            Logging.getLogger(__name__).error('%s', error)
            return 1

        return 0


def main():
    return CLI.run()


if __name__ == '__main__':
    sys.exit(main())
