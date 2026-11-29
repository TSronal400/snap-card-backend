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
    }
    if (sId.isNotEmpty && lId.isNotEmpty) {
      altImages.add('https://images.pokemontcg.io/$sId/${lId}_hires.png');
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
      name: json['name']?.toString() ?? 'Carta Pokémon',
      imageUrl: primaryImage,
      alternativeImages: fallbackList,
      category: json['category']?.toString() ?? 'Pokémon',
      rarity: json['rarity']?.toString() ?? 'Sin especificar',
      localId: lId,
      setId: sId,
      setName: json['set_name']?.toString() ?? '',
      hp: int.tryParse(json['hp']?.toString() ?? ''),
      types: parsedTypes,
      stage: json['stage']?.toString() ?? '',
      illustrator: json['illustrator']?.toString() ?? '',
      price: (json['price'] as num?)?.toDouble(),
    );
  }
}
