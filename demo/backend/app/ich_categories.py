"""Stable taxonomy IDs and bilingual category labels for planning preferences."""
CATEGORY_NAMES = {'literature': ('民间文学', 'Folk literature'), 'music': ('传统音乐', 'Traditional music'), 'dance': ('传统舞蹈', 'Traditional dance'), 'opera': ('传统戏剧', 'Traditional theater'), 'quyi': ('曲艺', 'Quyi (traditional performing arts)'), 'sports': ('传统体育、游艺与杂技', 'Traditional sports, games, and acrobatics'), 'fine_arts': ('传统美术', 'Traditional fine arts'), 'crafts': ('传统技艺', 'Traditional craftsmanship'), 'medicine': ('传统医药', 'Traditional medicine'), 'customs': ('民俗', 'Folk customs')}

def normalize_category_ids(value):
 if value is None:return []
 if not isinstance(value,list) or len(value)>10 or any(not isinstance(id,str) or id not in CATEGORY_NAMES for id in value):raise ValueError('Invalid heritage category IDs')
 return list(dict.fromkeys(value))

def inferred_categories(interests):
 values=interests if isinstance(interests,list) else [interests]
 return list(dict.fromkeys(id for text in values if isinstance(text,str) for id,names in CATEGORY_NAMES.items() if text.strip().casefold() in [name.casefold() for name in names]))
