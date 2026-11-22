"""Apply scoped repairs to the locally modified DOL Catacombs handlers."""
from pathlib import Path
root=Path('C:/Users/proje/source/repos/DOLSharp/GameServer')
def edit(name,old,new):
    path=root/name
    text=path.read_text(encoding='utf-8-sig')
    if new in text:return
    assert old in text, 'Unexpected handler contents: '+str(path)
    path.write_text(text.replace(old,new,1),encoding='utf-8')

edit('packets/Client/168/GameOpenRequestHandler.cs',
     'if(client.ClientType == eClientType.CatacombsHeadless) { }\n\t\t\t  packet.Skip(3);',
     'if (client.ClientType == eClientType.CatacombsHeadless)\n\t\t\t\tpacket.Skip(3); // Headless version prefix; retail starts with the UDP flag.')
edit('packets/Client/168/CryptKeyRequestHandler.cs',
     'if (packet.Length > 4)\n\t\t\t\t\tpacket.Skip(5);\n\t\t\t\tConsole.WriteLine(BitConverter.ToString(packet.ToArray()));',
     '// GSPacketIn.Load already strips the transport header. Read RC4/type at payload offset zero.')
edit('packets/Client/168/CryptKeyRequesttHandler.cs',
     '[PacketHandlerAttribute(PacketHandlerType.TCP, eClientPackets.CryptKeyRequest, "Handles legacy headless crypt key requests", eClientStatus.None)]',
     '// Kept for compatibility; only CryptKeyRequestHandler registers opcode F4.')
edit('packets/Client/168/CryptKeyRequestHandler.cs',
     'client.MinorBuild = (byte)packet.ReadByte();',
     'client.MinorBuild = (byte)packet.ReadByte();\n\t\t\t\tclient.MinorRev = packet.ReadString(1); // Historical five-byte legacy prefix.\n\t\t\t\tif (packet.DataSize == 6 || (rc4 == 1 && packet.DataSize == 262))\n\t\t\t\t\tclient.MinorRev = packet.ReadString(1); // Optional revision letter; do not consume the RC4 key.')
edit('packets/Server/PacketProcessor.cs',
     'Console.WriteLine(BitConverter.ToString(buffer));',
     '// Do not dump raw login traffic; it contains account credentials.')
print('DOL login packet repairs applied')
