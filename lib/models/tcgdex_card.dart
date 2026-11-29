import 'dart:convert';

class TcgdexCard {
  final String id;
  final String name;
  final String imageUrl;
  final List<String> alternativeImages;
  final String category;
  final String rarity;
  final String localId;
  final String setId;
  final String setName;
  final int? hp;
  final List<String> types;
  final String stage;
  final String illustrator;
  final double? price;

  TcgdexCard({
    required this.id,
    required this.name,
    required this.imageUrl,
    this.alternativeImages = const [],
    required this.category,
    required this.rarity,
    this.localId = '',
    this.setId = '',
    this.setName = '',
    this.hp,
    this.types = const [],
    this.stage = '',
    this.illustrator = '',
    this.price,
  });

  static String _fixTextEncoding(String value) {
    if (value.isEmpty) return value;
    final replacements = {
      'PokÃ©mon': 'Pokémon',
      'ComÃºn': 'Común',
      'Poco comÃºn': 'Poco común',
      'EnergÃ­a': 'Energía',
      'Rara Secreta': 'Rara Secreta',
      'Cartas de promociÃ³n': 'Cartas de promoción',
      'Holo-Rare': 'Holo Rara',
    };
    var fixed = value;
    for (final entry in replacements.entries) {
      fixed = fixed.replaceAll(entry.key, entry.value);
    }

    if (!fixed.contains('Ã') && !fixed.contains('Â')) return fixed;
    try {
      fixed = utf8.decode(latin1.encode(fixed), allowMalformed: false);
    } catch (_) {}
    return fixed;
  }

  factory TcgdexCard.fromJson(Map<String, dynamic> json) {
    final id = json['id']?.toString() ?? '';
    final image = json['image']?.toString() ?? '';
    final setId = (json['set_id'] as String?)?.toLowerCase() ?? '';
    final localId = json['local_id']?.toString() ?? '';
    final rawTypes = json['types'];

    String sId = setId;
    String lId = localId;
    if (id.contains('-')) {
      final parts = id.split('-');
      if (sId.isEmpty) sId = parts[0];
      if (lId.isEmpty) lId = parts.sublist(1).join('-');
    }

    // 1. PRIMARIA DIRECTA ULTRA RÁPIDA
    String primaryImage = '';
    if (image.trim().isNotEmpty) {
      String img = image.trim();
      primaryImage = img.endsWith('.png') || img.endsWith('.jpg') ? img : '$img/high.png';
    } else if (id.isNotEmpty) {
      primaryImage = 'https://assets.tcgdex.net/es/$id/high.png';
    } else {
      primaryImage = 'https://product-images.tcgplayer.com/fit-in/400x400/placeholder.jpg';
    }

    // 2. ALTERNATIVAS LIVIANAS (Máximo 2 para velocidad sin timeouts de red)
    final List<String> altImages = [];
    if (id.isNotEmpty) {
      altImages.add('https://assets.tcgdex.net/en/$id/high.png');
      if (id.contains('-')) {
        final slug = id.replaceAll('-', '/');
        altImages.add('https://assets.tcgdex.net/es/$slug/high.png');
        altImages.add('https://assets.tcgdex.net/en/$slug/high.png');
      }
    }
    if (sId.isNotEmpty && lId.isNotEmpty) {
      altImages.add('https://images.pokemontcg.io/$sId/${lId}_hires.png');
      altImages.add('https://assets.tcgdex.net/es/$sId/${lId.toLowerCase()}/low.png');
      altImages.add('https://assets.tcgdex.net/en/$sId/${lId.toLowerCase()}/low.png');
    }

    final fallbackList = altImages.where((url) => url != primaryImage).toSet().toList();

    List<String> parsedTypes = [];
    if (rawTypes is List) {
      parsedTypes = rawTypes.map((t) => t.toString()).toList();
    } else if (rawTypes is String && rawTypes.isNotEmpty) {
      try {
        final decoded = jsonDecode(rawTypes);
        if (decoded is List) {
          parsedTypes = decoded.map((t) => t.toString()).toList();
        } else {
          parsedTypes = [rawTypes];
        }
      } catch (_) {
        parsedTypes = rawTypes.split(',').map((t) => t.trim()).where((t) => t.isNotEmpty).toList();
      }
    }

    return TcgdexCard(
      id: id,
      name: _fixTextEncoding(json['name']?.toString() ?? 'Carta Pokémon'),
      imageUrl: primaryImage,
      alternativeImages: fallbackList,
      category: _fixTextEncoding(json['category']?.toString() ?? 'Pokémon'),
      rarity: _fixTextEncoding(json['rarity']?.toString() ?? 'Sin especificar'),
      localId: lId,
      setId: sId,
      setName: _fixTextEncoding(json['set_name']?.toString() ?? ''),
      hp: int.tryParse(json['hp']?.toString() ?? ''),
      types: parsedTypes,
      stage: json['stage']?.toString() ?? '',
      illustrator: json['illustrator']?.toString() ?? '',
      price: (json['price'] as num?)?.toDouble(),
    );
  }
}
