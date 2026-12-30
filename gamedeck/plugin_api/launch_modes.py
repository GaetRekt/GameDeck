"""Only answer a launch request created by a Steam-user wrapper; no executable RPC."""
class LaunchModesRpcMixin:
    async def get_launch_mode_requests(self):
        service = getattr(self.app, 'launch_modes', None)
        return {'ok': bool(service and service.active), 'requests': service.requests.snapshot() if service else [],
                'status': service.status() if service else {'active': False, 'error': 'mode_service_unavailable'}}

    async def respond_launch_mode(self, token: str, game_id: str, revision: str, mode: str = None):
        service = getattr(self.app, 'launch_modes', None)
        if service is None:return {'ok': False, 'error': 'launch_request_expired'}
        return await service.respond(token, game_id, revision, mode)

    async def arm_launch_mode(self, game_id: str, mode: str):
        service = getattr(self.app, 'launch_modes', None)
        if service is None or not service.active:return {'ok': False, 'error': 'mode_service_unavailable'}
        try:service.requests.direct.arm(game_id, mode)
        except ValueError as exc:return {'ok': False, 'error': str(exc)}
        return {'ok': True}
