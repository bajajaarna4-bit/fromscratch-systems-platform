from typing import Dict, Any, List
from packages.plugin-sdk.nexus_sdk import BaseNexusPlugin

class PluginRegistry:
    def __init__(self):
        self._plugins: Dict[str, BaseNexusPlugin] = {}

    def register_plugin(self, plugin: BaseNexusPlugin):
        self._plugins[plugin.manifest.id] = plugin

    def get_plugin(self, plugin_id: str) -> BaseNexusPlugin:
        return self._plugins.get(plugin_id)

    def list_manifests(self) -> List[Dict[str, Any]]:
        return [p.manifest.model_dump() for p in self._plugins.values()]

plugin_registry = PluginRegistry()
