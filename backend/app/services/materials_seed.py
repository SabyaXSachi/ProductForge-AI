"""Seed the default material library on first run."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Material

DEFAULT_MATERIALS = [
    # name, category, colour, finish, description, prompt_description
    ("Walnut Wood", "wood", "dark brown", "satin lacquer",
     "Premium hardwood with a rich, straight grain, used in high-end furniture.",
     "dark walnut wood with visible straight grain, satin lacquer finish, warm brown tones"),
    ("Oak Wood", "wood", "light honey", "oiled",
     "Durable hardwood with a prominent open grain.",
     "natural oak wood with prominent open grain, light honey colour, oiled matte finish"),
    ("Birch Plywood", "wood", "pale blond", "matte",
     "Layered plywood with a clean, uniform face, common in modern furniture.",
     "birch plywood with fine uniform grain, pale blond colour, matte sealed surface"),
    ("Aluminium", "metal", "silver", "brushed",
     "Lightweight metal with a soft directional sheen.",
     "brushed aluminium with fine directional grain, silver metallic sheen"),
    ("Stainless Steel", "metal", "cool silver", "polished",
     "Corrosion-resistant steel with a bright reflective surface.",
     "polished stainless steel, mirror-like reflective surface with soft studio reflections"),
    ("Anodised Aluminium", "metal", "space grey", "anodised matte",
     "Aluminium with a durable matte ceramic-like coating.",
     "anodised aluminium in space grey, even matte metallic surface"),
    ("Copper", "metal", "warm reddish", "brushed",
     "Warm-toned metal that develops a patina over time.",
     "brushed copper with warm reddish metallic tones and subtle patina"),
    ("ABS Plastic", "plastic", "matte black", "soft-touch",
     "Rigid engineering plastic common in electronics housings.",
     "matte black ABS plastic with soft-touch finish, subtle surface texture"),
    ("Polycarbonate", "plastic", "transparent smoke", "glossy",
     "Impact-resistant transparent plastic.",
     "smoke-tinted translucent polycarbonate, glossy smooth surface"),
    ("Tempered Glass", "glass", "clear", "polished",
     "Clear safety glass with crisp edges.",
     "clear tempered glass with crisp polished edges and realistic transparency"),
    ("Frosted Glass", "glass", "translucent white", "frosted",
     "Glass with a soft diffused surface.",
     "frosted glass with soft diffused translucent surface, gentle light scattering"),
    ("Porcelain Ceramic", "ceramic", "warm white", "glazed",
     "Smooth glazed ceramic used in tableware and appliances.",
     "glazed porcelain ceramic in warm white, smooth even reflective glaze"),
    ("Matte Ceramic", "ceramic", "stone grey", "unglazed",
     "Ceramic with a dry, stone-like texture.",
     "unglazed matte ceramic in stone grey with fine granular texture"),
    ("Cotton Canvas", "fabric", "natural beige", "woven matte",
     "Heavy woven textile with visible weave structure.",
     "cotton canvas fabric in natural beige with visible tight weave texture"),
    ("Wool Felt", "fabric", "charcoal grey", "matted",
     "Dense pressed wool with a soft uniform surface.",
     "charcoal grey wool felt with dense matted fibrous surface"),
    ("Full-Grain Leather", "leather", "cognac brown", "semi-aniline",
     "Premium leather with natural grain and subtle sheen.",
     "full-grain leather in cognac brown with natural pore texture and soft sheen"),
    ("Carbon Fibre", "composite", "black", "glossy clear-coat",
     "Woven carbon composite with a distinctive twill pattern.",
     "carbon fibre composite with visible 2x2 twill weave under glossy clear coat"),
    ("Concrete", "mineral", "light grey", "sealed matte",
     "Cast concrete with fine aggregate texture, used in furniture and decor.",
     "cast concrete in light grey with fine aggregate texture and sealed matte surface"),
    ("Brass", "metal", "warm gold", "polished",
     "Golden-toned alloy used for premium hardware details.",
     "polished brass with warm golden metallic reflections"),
    ("Silicone Rubber", "polymer", "soft grey", "matte",
     "Flexible rubber-like polymer with a velvety touch.",
     "soft-touch matte silicone rubber in neutral grey, slight subsurface look"),
]


def seed_materials(db: Session) -> int:
    existing = db.scalar(select(Material.name).limit(1))
    if existing is not None:
        return 0
    for name, category, colour, finish, description, prompt_desc in DEFAULT_MATERIALS:
        db.add(
            Material(
                name=name,
                category=category,
                description=description,
                colour=colour,
                finish=finish,
                prompt_description=prompt_desc,
                is_custom=False,
            )
        )
    db.commit()
    return len(DEFAULT_MATERIALS)
