from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

from gms.content import ContentBundle, load_content
from gms.content.models import Ending, Event, EvilGod, Origin, ShopItem, Spell, Talent
from gms.game import GameEngine, GameRuleError, GameState, GameStatus

TEMPLATES_DIR = Path(__file__).parent / "templates"
STATIC_DIR = Path(__file__).parent / "static"


def create_app(bundle: ContentBundle | None = None, content_path: str | Path = "content") -> FastAPI:
    bundle = bundle or load_content(content_path)
    app = FastAPI(title="God of Magic Simulator")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    engine = GameEngine(bundle, seed=7)

    app.state.bundle = bundle
    app.state.engine = engine
    app.state.game = None
    app.state.error = None

    def view_context(request: Request, game: GameState, error: str | None = None) -> dict:
        known_spells = [
            bundle.require(spell_id) for spell_id in game.character.known_spells if spell_id in bundle.documents
        ]
        world_ending = bundle.documents.get(game.world_ending_id or "")
        life_ending = bundle.documents.get(game.life_ending_id or "")
        initial_talent = (
            bundle.documents.get(game.character.talents[0])
            if game.character.talents
            else None
        )
        current_event = engine.current_event(game)
        event_choices = []
        if current_event:
            for choice in current_event.choices:
                event_choices.append(
                    {
                        "choice": choice,
                        "available": engine.choice_available(game, choice),
                        "requirements": engine.requirements_text(choice.requirements),
                    }
                )
        resolution_options = []
        for event in engine.available_resolutions(game):
            choices = [
                {
                    "choice": choice,
                    "available": engine.choice_available(game, choice),
                    "requirements": engine.requirements_text(choice.requirements),
                }
                for choice in event.choices
            ]
            resolution_options.append(
                {
                    "event": event,
                    "available": any(item["available"] for item in choices),
                    "choices": choices,
                }
            )
        return {
            "request": request,
            "game": game,
            "year": engine.year(game),
            "month": engine.month(game),
            "known_spells": [spell for spell in known_spells if isinstance(spell, Spell)],
            "current_event": current_event,
            "event_choices": event_choices,
            "resolutions": resolution_options,
            "world_ending": world_ending if isinstance(world_ending, Ending) else None,
            "life_ending": life_ending if isinstance(life_ending, Ending) else None,
            "initial_talent": initial_talent if isinstance(initial_talent, Talent) else None,
            "resource_labels": {
                "gold": "金币", "reputation": "声望", "knowledge": "知识", "survival": "生存资源",
            },
            "action_labels": {
                "meditate": "冥想", "study": "研习", "adventure": "冒险",
            },
            "artifact_offers": [
                doc for doc in bundle.by_kind("shop_item")
                if isinstance(doc, ShopItem) and doc.id in game.shop_artifact_offers
            ],
            "fixed_potions": [
                doc for doc in bundle.by_kind("shop_item")
                if isinstance(doc, ShopItem) and doc.item_type == "potion"
            ],
            "shop_grade_labels": {
                "IRON": "铁铸", "MITHRIL": "秘银", "ASTRAL": "星辉",
                "DRAGON": "龙曜", "DEMIGOD": "半神", "GOD": "神级",
            },
            "shop_probabilities": engine.artifact_grade_weights(game.character.mage_level),
            "required_talent_names": {
                doc.id: doc.name for doc in bundle.by_kind("talent") if isinstance(doc, Talent)
            },
            "gold": game.character.resources.get("gold", 0),
            "growth_labels": {
                "research": "研习", "adventure": "冒险", "meditation": "冥想",
            },
            "plunder_ready": bool(game.flags.get("plunder_ready")),
            "mage_stage": engine.mage_stage(game.character.mage_level),
            "meditation_gain": engine.meditation_gain(game.character.mage_level),
            "can_certify": engine.can_certify(game),
            "certification_hint": engine.certification_gate_error(game),
            "plunder_element_label": "/".join(
                {
                    "fire": "火焰", "ice": "冰霜", "thunder": "雷霆", "wind": "疾风",
                }.get(element, element)
                for element in game.flags.get("last_monster_elements", [])
            )
            or "随机元素",
            "survival_power": engine.survival_power(game),
            "final_magic_power": engine.final_magic_power(game),
            "error": error,
        }

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        origins = [doc for doc in bundle.by_kind("origin") if isinstance(doc, Origin)]
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"request": request, "origins": origins},
        )

    @app.api_route("/new", methods=["GET", "POST"], response_class=HTMLResponse)
    def new_game(
        request: Request,
        origin_id: str = "origin.starting_town",
        talent_id: str | None = None,
    ):
        origin = bundle.documents.get(origin_id)
        if not isinstance(origin, Origin):
            raise HTTPException(status_code=400, detail=f"unknown origin: {origin_id}")

        if request.method == "POST":
            if not talent_id:
                raise HTTPException(status_code=400, detail="talent_id is required")
            try:
                game = engine.new_game(origin_id, talent_id)
            except (GameRuleError, KeyError) as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            app.state.game = game
            return RedirectResponse(url="/play", status_code=303)

        if not talent_id:
            talents = engine.draw_initial_talents(origin.id, count=5)
            return templates.TemplateResponse(
                request=request,
                name="talent_select.html",
                context={"request": request, "origin": origin, "talents": talents},
            )

        return RedirectResponse(url=f"/new?origin_id={origin_id}", status_code=303)

    @app.get("/play", response_class=HTMLResponse)
    def play(request: Request):
        game = app.state.game
        if game is None:
            return RedirectResponse(url="/", status_code=303)
        return templates.TemplateResponse(
            request=request,
            name="play.html",
            context=view_context(request, game, app.state.error),
        )

    @app.get("/action")
    @app.get("/choose")
    @app.get("/resolve")
    @app.get("/plunder")
    @app.get("/certify")
    @app.get("/buy")
    def stale_mutation_url():
        return RedirectResponse(url="/play", status_code=303)

    @app.post("/action")
    def action(request: Request, action: str, months: int = 1):
        game = app.state.game
        if game is None:
            return RedirectResponse(url="/", status_code=303)
        try:
            app.state.game = engine.act(game, action, months=months)
            app.state.error = None
        except GameRuleError as exc:
            app.state.error = str(exc)
        return RedirectResponse(url="/play", status_code=303)

    @app.post("/choose")
    def choose(request: Request, choice_id: str):
        game = app.state.game
        if game is None:
            return RedirectResponse(url="/", status_code=303)
        try:
            app.state.game = engine.choose(game, choice_id)
            app.state.error = None
        except (GameRuleError, KeyError) as exc:
            app.state.error = str(exc)
        return RedirectResponse(url="/play", status_code=303)

    @app.post("/buy")
    def buy(request: Request, item_id: str):
        game = app.state.game
        if game is None:
            return RedirectResponse(url="/", status_code=303)
        try:
            app.state.game = engine.buy_item(game, item_id)
            app.state.error = None
        except (GameRuleError, KeyError) as exc:
            app.state.error = str(exc)
        return RedirectResponse(url="/play", status_code=303)

    @app.post("/certify")
    def certify(request: Request):
        game = app.state.game
        if game is None:
            return RedirectResponse(url="/", status_code=303)
        try:
            app.state.game = engine.certify_mage(game)
            app.state.error = None
        except GameRuleError as exc:
            app.state.error = str(exc)
        return RedirectResponse(url="/play", status_code=303)

    @app.post("/plunder")
    def plunder(request: Request, choice: str):
        game = app.state.game
        if game is None:
            return RedirectResponse(url="/", status_code=303)
        try:
            app.state.game = engine.claim_plunder(game, choice)
            app.state.error = None
        except (GameRuleError, KeyError) as exc:
            app.state.error = str(exc)
        return RedirectResponse(url="/play", status_code=303)

    @app.post("/resolve")
    def resolve(request: Request, event_id: str):
        game = app.state.game
        if game is None:
            return RedirectResponse(url="/", status_code=303)
        try:
            app.state.game = engine.begin_resolution(game, event_id)
            app.state.error = None
        except (GameRuleError, KeyError) as exc:
            app.state.error = str(exc)
        return RedirectResponse(url="/play", status_code=303)

    return app


def main() -> None:
    import uvicorn

    uvicorn.run("gms.web.app:create_app", factory=True, host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
