"""Complete pointer/reference-returning declaration documentation."""
from pathlib import Path
import re
root = Path(__file__).resolve().parents[1]
summaries = {
    'Ensure': 'Returns the body\'s blending animation instance, creating and binding it when necessary.',
    'CreateAnimInstanceProxy': 'Creates the proxy that evaluates blended poses during Unreal animation updates.',
    'Item': 'Finds a confirmed owned item by classic inventory slot; returns nullptr for an empty slot.',
    'ImportTextureAsset': 'Imports or resolves the named source texture as an Unreal asset.',
    'ImportAtlas': 'Imports the decoded terrain atlas as a texture; reports failure through Error.',
    'DefaultMaterial': 'Resolves or prepares the terrain material using the supplied atlas texture.',
    'DaocPrepareWeatherAssets': 'Prepares reusable weather assets from host inputs; reports authoring failure through Error.',
    'PrepareAnimationSet': 'Authors a GPU animation provider for the equipped template and supplied clips.',
    'GetCatalog': 'Returns the prepared catalog currently bound to this presenter.',
    'CreateBatch': 'Creates a compatible appearance batch within the configured limit, or returns nullptr.',
    'GetCombatIdleClip': 'Resolves the ready stance for the current weapon and combat presentation.',
    'GetReturnLocomotionClip': 'Returns the locomotion clip selected for the transition out of an action.',
    'Resolve': 'Resolves the named animation key through the bound combat animation catalog.',
    'GetUITheme': 'Returns the gameplay theme used to style this HUD.',
    'GetCombat': 'Returns the local player combat component, or nullptr when unavailable.',
    'GetDeveloper': 'Returns the local developer component, or nullptr when unavailable.',
    'GetViewState': 'Returns the combat snapshot cached for the current UI refresh.',
    'GetViewTargets': 'Returns the visible target list cached for UI presentation.',
    'GetInformation': 'Returns the latest developer inspection information for display.',
    'GetPreviewMaterial': 'Returns the material bound to the frontend character preview.',
    'GetTheme': 'Resolves the frontend presentation theme.',
    'GetSession': 'Returns the game-instance session used by frontend operations.',
    'Image': 'Resolves a named theme image; returns nullptr when the key has no loaded texture.',
    'SpawnDefaultPawnAtTransform_Implementation': 'Spawns the gameplay pawn using the prepared zone entry transform.',
    'ResolveCharacterMesh': 'Resolves an imported character mesh by server model ID; returns nullptr when unavailable.',
    'GetTickableGameObjectWorld': 'Returns the active world used to schedule session ticks.',
    'GetWorld': 'Returns the world currently associated with this game-instance subsystem.',
    'GetRenderHost': 'Returns the active actor that owns session zone rendering.',
    'Get': 'Finds the game-instance session for a world context; returns nullptr when unavailable.',
    'FindImportedNif': 'Finds a prepared fixture record by source NIF name; returns nullptr when absent.',
    'CheckedName': 'Returns the character name associated with the latest name-availability check.',
    'Combat': 'Returns the current decoded combat snapshot; valid while this client exists.',
    'Inventory': 'Returns the current decoded inventory snapshot; valid while this client exists.',
    'Trainer': 'Returns the current decoded trainer snapshot; valid while this client exists.',
    'Error': 'Returns the latest connection or protocol error description.',
    'Players': 'Returns replicated entities keyed by server object ID, including remote players and mobs.',
    'Characters': 'Returns the latest server character roster.',
    'CurrentWeather': 'Returns the latest decoded server weather front.',
    'StateName': 'Returns a stable display label for a protocol connection state.',
}
tick = {
    'CamelotClient.h': 'Polls handshake, replication and request deadlines using monotonic time in seconds.',
    'CamelotPlayerPreview.h': 'Refreshes the visible preview and advances its presentation clock.',
    'DaocCombatHUD.h': 'Updates gameplay panels, chat and trainer presentation from session state.',
    'DaocFrontendHUD.h': 'Updates frontend session feedback and character preview presentation.',
    'DaocPlayerCharacter.h': 'Updates local movement, terrain following and character presentation.',
    'DaocWeatherSubsystem.h': 'Blends weather presentation and updates shelter, particles and scene settings.',
}
refresh = {
    'CamelotCharacterMenu.h': 'Refreshes character, skill and equipment pages from confirmed player state.',
    'CamelotPlayerPreview.h': 'Refreshes the preview mesh and equipment from the local player appearance.',
    'CamelotInventoryUI.h': 'Refreshes equipment and backpack slots from the confirmed inventory snapshot.',
    'CamelotGameHUD.h': 'Refreshes status, hotbars, chat and open character pages from HUD snapshots.',
    'CamelotTrainerWindow.h': 'Refreshes training choices, point balances and pending-request feedback.',
}
pattern = re.compile(r'^\s*(?:virtual |static |inline |explicit |constexpr )?(?:[\w:<>,]+(?:\s+[\w:<>,]+)*[\s*&]+)(\w+)\([^;]*\)(?: const)?(?: override)?\s*(?:;|\{)?$')
for path in (root / 'Source').rglob('*.h'):
    lines = path.read_text().splitlines()
    for i in range(len(lines)-1, -1, -1):
        m = pattern.match(lines[i])
        if not m or m[1] not in summaries: continue
        anchor = i
        while anchor and lines[anchor-1].lstrip().startswith(('UFUNCTION(', 'UPROPERTY(')): anchor -= 1
        if anchor and (lines[anchor-1].lstrip().startswith('///') or lines[anchor-1].strip().endswith('*/')): continue
        indent = re.match(r'\s*', lines[i]).group()
        lines.insert(anchor, indent + '/// ' + summaries[m[1]])
    text = '\n'.join(lines)+'\n'
    if path.name in tick:
        text = text.replace('/// Advances this interface using its supplied elapsed time and current state.', '/// '+tick[path.name])
    if path.name in refresh:
        text = text.replace('/// Refreshes this view from its bound state without creating authoritative gameplay results.', '/// '+refresh[path.name])
    if path.name == 'DaocInventoryTypes.h':
        text = text.replace('int32 Weight = 0; // Tenths of a pound.', 'int32 Weight = 0;')
    path.write_text(text, newline='\n')
