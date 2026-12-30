"""Domain mixins composing GameDeck's public Decky RPC surface."""
from .launch_modes import LaunchModesRpcMixin
from .community import CommunityRpcMixin
from .community_spaces import CommunitySpacesRpcMixin
from .community_join import CommunityJoinRpcMixin
from .community_standalone import CommunityStandaloneRpcMixin
from .keyboard_layout import KeyboardLayoutRpcMixin
from .steam_live import SteamLiveRpcMixin
from .game_page import GamePageRpcMixin
from .presence import PresenceRpcMixin
from .saves import SavesRpcMixin
from .game_language import GameLanguageRpcMixin
from .achievements import AchievementsRpcMixin
from .players_online import PlayersOnlineRpcMixin
from .proton_choice import ProtonChoiceRpcMixin
from .local_install import LocalInstallRpcMixin
from .status import StatusRpcMixin
from .library import LibraryRpcMixin
from .transfers import TransferRpcMixin
from .providers import ProviderRpcMixin
from .plugin_update import PluginUpdateRpcMixin
from .catalog import CatalogRpcMixin
from .catalog_population import CatalogPopulationRpcMixin
from .certification import CertificationRpcMixin
from .install_folder import InstallFolderRpcMixin
from .staging import StagingRpcMixin
from .launch_descriptor import LaunchDescriptorRpcMixin
from .boundary import guard

class PluginRpcMixin(
    LaunchModesRpcMixin, CommunityRpcMixin, CommunitySpacesRpcMixin, CommunityJoinRpcMixin, CommunityStandaloneRpcMixin, KeyboardLayoutRpcMixin, SteamLiveRpcMixin, GamePageRpcMixin, PresenceRpcMixin, SavesRpcMixin, GameLanguageRpcMixin, AchievementsRpcMixin, PlayersOnlineRpcMixin, ProtonChoiceRpcMixin, LocalInstallRpcMixin, StatusRpcMixin, LibraryRpcMixin, TransferRpcMixin, ProviderRpcMixin,
    PluginUpdateRpcMixin, CatalogRpcMixin, CatalogPopulationRpcMixin, CertificationRpcMixin, InstallFolderRpcMixin, StagingRpcMixin, LaunchDescriptorRpcMixin,
):
    pass

guard(PluginRpcMixin)  # every public RPC: declared argument types, call counts and time

__all__ = ['PluginRpcMixin']
