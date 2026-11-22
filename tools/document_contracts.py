"""Document reviewed snapshot contracts and declaration-specific ownership."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
fields = {
    'DaocTrainerTypes.h': {
        'Index': 'Server line index within its training category; protocol encoding is handled by the session.',
        'NextCost': 'Server-reported cost of the next rank; later ranks may have different costs.',
        'MaximumRank': 'Conservative client allocation limit derived from available training data.',
        'Revision': 'Snapshot identity used to reject requests from stale trainer views.',
        'ObjectId': 'Server object ID of the trainer associated with this interaction.',
        'bPending': 'An allocation is awaiting server acknowledgement; further requests are blocked.',
        'bSpecsKnown': 'A specialization list has been received, including a confirmed empty list.',
        'bRealmKnown': 'A realm-ability list has been received, including a confirmed empty list.',
        'SpecializationPoints': 'Unspent specialization points reported by the server.',
        'RealmPoints': 'Unspent realm-ability training points, rather than lifetime realm points earned.',
    },
    'DaocInventoryTypes.h': {
        'Slot': 'Classic server inventory slot ID, rather than the position in the Items array.',
        'Count': 'Decoded stack count; non-stackable equipment normally has a count of one.',
        'Model': 'Server item appearance model ID used to resolve presentation assets.',
        'Weight': 'Server item weight in tenths of a pound.',
        'Revision': 'Snapshot identity required by inventory requests; stale views cannot move items.',
        'bEquipmentKnown': 'Equipment contents have been received, including confirmed empty slots.',
        'bBackpackKnown': 'Backpack contents have been received, including confirmed empty slots.',
        'DetailSlot': 'Classic slot associated with DetailText, or INDEX_NONE when no detail is selected.',
        'DetailText': 'Server-provided item detail text associated with DetailSlot.',
    },
    'DaocWeatherTypes.h': {
        'bKnown': 'True after a weather front has been received for the current session.',
        'RegionId': 'Server region containing this weather front; distinct from a zone ID.',
        'FrontX': 'Weather-front position in server coordinate units.',
        'Width': 'Weather-front width in server coordinate units.',
    },
}

for path in (root / 'Source').rglob('*.h'):
    lines = path.read_text().splitlines()
    for i in range(len(lines) - 1, -1, -1):
        # Existing property comments belong to declarations and should appear on hover.
        if lines[i].lstrip().startswith('UPROPERTY('):
            j = i - 1
            while j >= 0 and lines[j].lstrip().startswith('//'):
                if not lines[j].lstrip().startswith('///'):
                    lines[j] = lines[j].replace('//', '///', 1)
                j -= 1
        for name, text in fields.get(path.name, {}).items():
            if re.search(r'\b' + name + r'\s*(?:=|;)', lines[i]) and i and lines[i-1].lstrip().startswith('UPROPERTY('):
                anchor = i - 1
                if anchor == 0 or not lines[anchor-1].lstrip().startswith('///'):
                    indent = re.match(r'\s*', lines[i]).group()
                    lines.insert(anchor, indent + '/// ' + text)
    text = '\n'.join(lines) + '\n'
    if path.name == 'CamelotPlayerPreview.h':
        text = text.replace('/// Forwards the character release request through the session.', '/// Destroys the preview actor and releases its capture and render-target resources.')
        text = text.replace('    UTextureRenderTarget2D *GetRenderTarget()', '    /// Returns the active preview texture, or nullptr while preview resources are released.\n    UTextureRenderTarget2D *GetRenderTarget()')
    if path.name == 'CamelotLiveCrowd.h':
        text = text.replace('/// Initializes this interface and its required ownership or presentation dependencies.', '/// Binds crowd presentation to a world and its prepared animation-provider catalog.')
    if path.name == 'DaocNetworkSubsystem.h':
        text = text.replace('/// Initializes this interface and its required ownership or presentation dependencies.', '/// Creates game-instance session state and registers world lifecycle callbacks.')
        text = text.replace('/// Advances this interface using its supplied elapsed time and current state.', '/// Polls transport, advances protocol deadlines and updates session presentation on the game thread.')
    delegates = {
        'FDaocAppearanceChanged': 'Notifies observers of confirmed appearance changes for a server object ID.',
        'FDaocCombatEventReceived': 'Publishes a decoded server combat event for gameplay presentation.',
        'FDaocConnectionChanged': 'Publishes session connection state and any associated error description.',
        'FDaocWeatherChanged': 'Publishes the selected visual precipitation and its target blend intensity.',
    }
    for name, summary in delegates.items():
        text = re.sub(r'(?m)^(DECLARE_[^\n]*\(' + name + r'\b)', '/// ' + summary + '\n\\1', text)
    path.write_text(text, newline='\n')
