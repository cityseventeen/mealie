"""Three people in three groups, two circles, and only Bruno is in both."""

from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

import pytest
import sqlalchemy as sa

import tests.data as test_data
from mealie.db.db_setup import session_context
from mealie.db.models.circles import CircleMember
from mealie.schema.recipe.recipe import RecipeOut

from .conftest import CIRCLES, Person


@dataclass
class Scene:
    anna: Person
    bruno: Person
    carla: Person
    family: str
    friends: str
    recipes: dict[str, RecipeOut]
    shares: dict[str, str]


def add_files(person: Person, recipe: RecipeOut) -> None:
    image = Path(test_data.images_test_image_1).read_bytes()
    person.call(
        "PUT",
        f"/api/recipes/{recipe.slug}/image",
        data={"extension": "jpg"},
        files={"image": image},
    )
    person.call(
        "POST",
        f"/api/recipes/{recipe.slug}/assets",
        data={"name": "card", "icon": "mdi-file", "extension": "txt"},
        files={"file": b"grandma's card"},
    )


@pytest.fixture
def scene(anna: Person, bruno: Person, carla: Person) -> Scene:
    family, friends = anna.circle("Family"), carla.circle("Friends")
    anna.invite(family, bruno)
    carla.invite(friends, bruno)

    recipes = {
        "anna": anna.recipe("Risotto of Anna", description="with saffron"),
        "bruno": bruno.recipe("Focaccia of Bruno"),
        "carla": carla.recipe("Tiramisu of Carla"),
        "secret": anna.recipe("Secret of Anna"),
    }
    add_files(anna, recipes["anna"])
    shares = {
        "anna": anna.share(family, recipes["anna"]),
        "bruno": bruno.share(family, recipes["bruno"]),
        "carla": carla.share(friends, recipes["carla"]),
    }
    return Scene(anna, bruno, carla, family, friends, recipes, shares)


def share_paths(share_id: str) -> list[str]:
    share = f"{CIRCLES}/shares/{share_id}"
    return [
        share,
        f"{share}/images/original.webp",
        f"{share}/images/min-original.webp",
        f"{share}/assets/card.txt",
        f"{share}/exports/pdf",
    ]


def assert_hidden(person: Person, share_id: str) -> None:
    """Every way to reach a shared recipe answers as if it did not exist"""
    for path in share_paths(share_id):
        person.call("GET", path, 404)
    person.call("POST", f"{CIRCLES}/shares/{share_id}/copy", 404)
    person.call("DELETE", f"{CIRCLES}/shares/{share_id}", 404)


def test_each_person_sees_only_their_circles(scene: Scene):
    assert scene.anna.sees(scene.family) == {"Risotto of Anna", "Focaccia of Bruno"}
    assert scene.bruno.sees(scene.family) == {"Risotto of Anna", "Focaccia of Bruno"}
    assert scene.bruno.sees(scene.friends) == {"Tiramisu of Carla"}
    assert scene.carla.sees(scene.friends) == {"Tiramisu of Carla"}

    assert [circle["name"] for circle in scene.anna.get(CIRCLES)] == ["Family"]
    assert [circle["name"] for circle in scene.bruno.get(CIRCLES)] == ["Family", "Friends"]
    for person, circle in ((scene.anna, scene.friends), (scene.carla, scene.family)):
        person.get(f"{CIRCLES}/{circle}", 404)
        person.get(f"{CIRCLES}/{circle}/recipes", 404)
        person.get(f"{CIRCLES}/{circle}/invitations", 404)
        person.call("POST", f"{CIRCLES}/{circle}/invitations", 404, json={})
        person.call("PUT", f"{CIRCLES}/{circle}", 404, json={"name": "x"})
        person.call("DELETE", f"{CIRCLES}/{circle}", 404)
        person.call("POST", f"{CIRCLES}/{circle}/leave", 404)


def test_a_shared_recipe_is_complete_for_members_and_hidden_from_others(scene: Scene):
    for path in share_paths(scene.shares["anna"]):
        scene.bruno.call("GET", path)
    detail = scene.bruno.get(share_paths(scene.shares["anna"])[0])
    assert detail["description"] == "with saffron"
    assert detail["ownerName"] == scene.anna.user.full_name
    assert detail["circleName"] == "Family"
    assert not detail["isMine"]
    assert not detail["canRemove"]
    assert detail["myRecipe"] is None
    own = scene.anna.get(share_paths(scene.shares["anna"])[0])
    assert (own["isMine"], own["canRemove"], own["myRecipe"]) == (True, True, scene.recipes["anna"].slug)
    # Anna owns the circle, so she can take out Bruno's recipe too
    assert scene.anna.get(share_paths(scene.shares["bruno"])[0])["canRemove"]

    assert_hidden(scene.carla, scene.shares["anna"])
    assert_hidden(scene.anna, scene.shares["carla"])


def test_nothing_is_visible_without_logging_in(scene: Scene):
    scene.anna.client.cookies.clear()
    assert scene.anna.client.get(f"{CIRCLES}/about").json() == {"enabled": True}
    for path in [CIRCLES, f"{CIRCLES}/{scene.family}/recipes", *share_paths(scene.shares["anna"])]:
        assert scene.anna.client.get(path).status_code == 401


def test_search_stays_inside_the_circle(scene: Scene):
    assert scene.bruno.sees(scene.family, "saffron") == {"Risotto of Anna"}
    assert scene.bruno.sees(scene.family, "tiramisu") == set()
    assert scene.bruno.sees(scene.family, "secret") == set()
    assert scene.anna.sees(scene.family, "secret") == set()


def test_revoking_a_share_hides_it_everywhere(scene: Scene):
    scene.anna.call("DELETE", f"{CIRCLES}/shares/{scene.shares['anna']}", 204)
    assert scene.bruno.sees(scene.family) == {"Focaccia of Bruno"}
    assert_hidden(scene.bruno, scene.shares["anna"])
    assert_hidden(scene.anna, scene.shares["anna"])


def test_leaving_takes_the_recipes_along_both_ways(scene: Scene):
    scene.bruno.call("POST", f"{CIRCLES}/{scene.family}/leave", 204)
    assert scene.anna.sees(scene.family) == {"Risotto of Anna"}
    assert_hidden(scene.anna, scene.shares["bruno"])
    assert_hidden(scene.bruno, scene.shares["anna"])
    scene.bruno.get(f"{CIRCLES}/{scene.family}", 404)
    # The other circle is untouched
    assert scene.bruno.sees(scene.friends) == {"Tiramisu of Carla"}

    # Coming back does not share the old recipes again
    scene.anna.invite(scene.family, scene.bruno)
    assert scene.anna.sees(scene.family) == {"Risotto of Anna"}
    assert scene.bruno.sees(scene.family) == {"Risotto of Anna"}


def test_removing_a_member_works_like_leaving(scene: Scene):
    scene.anna.call("DELETE", f"{CIRCLES}/{scene.family}/members/{scene.bruno.id}")
    assert scene.anna.sees(scene.family) == {"Risotto of Anna"}
    assert_hidden(scene.bruno, scene.shares["anna"])


def test_deleting_a_circle_hides_its_recipes_and_keeps_them_with_their_owners(scene: Scene):
    scene.anna.call("DELETE", f"{CIRCLES}/{scene.family}", 204)
    for share in ("anna", "bruno"):
        assert_hidden(scene.anna, scene.shares[share])
        assert_hidden(scene.bruno, scene.shares[share])
    scene.anna.get(f"/api/recipes/{scene.recipes['anna'].slug}")
    scene.bruno.get(f"/api/recipes/{scene.recipes['bruno'].slug}")


def test_deleting_a_recipe_removes_it_from_the_circle(scene: Scene):
    scene.anna.call("DELETE", f"/api/recipes/{scene.recipes['anna'].slug}")
    assert scene.bruno.sees(scene.family) == {"Focaccia of Bruno"}
    assert_hidden(scene.bruno, scene.shares["anna"])
    assert scene.bruno.get(CIRCLES)[0]["recipeCount"] == 1


def test_the_original_api_gives_circle_members_no_new_access(scene: Scene):
    recipe = scene.recipes["anna"]
    for key in (recipe.slug, recipe.id):
        scene.bruno.get(f"/api/recipes/{key}", 404)
        scene.bruno.call("GET", f"/api/recipes/{key}/exports/pdf", 404)
        scene.bruno.call("PATCH", f"/api/recipes/{key}", 404, json={"description": "changed"})
        scene.bruno.call("DELETE", f"/api/recipes/{key}", 404)
    names = {row["name"] for row in scene.bruno.get("/api/recipes?perPage=-1")["items"]}
    assert names == {"Focaccia of Bruno"}
    scene.bruno.call("POST", "/api/shared/recipes", 404, json={"recipeId": str(recipe.id)})
    assert scene.anna.get(f"/api/recipes/{recipe.slug}")["description"] == "with saffron"


def test_members_never_learn_the_id_that_opens_the_unprotected_media_routes(scene: Scene):
    recipe = scene.recipes["anna"]
    scene.anna.call(
        "PATCH",
        f"/api/recipes/{recipe.slug}",
        json={
            "description": f'With saffron: <img src="/api/media/recipes/{recipe.id}/assets/card.txt">',
            "recipeIngredient": [
                {"title": f"Id {recipe.id}", "note": f"/api/media/recipes/{recipe.id}/assets/card.txt"}
            ],
            "recipeInstructions": [
                {"text": f'Look: <img src="/api/media/recipes/{recipe.id}/assets/card.txt">'},
                {"title": f"Id {recipe.id}", "summary": f"Id {recipe.id.hex}", "text": f"Id {str(recipe.id).upper()}"},
            ],
            "notes": [
                {
                    "title": f"Id {recipe.id}",
                    "text": f"/api/media/recipes/{str(recipe.id).upper()}/images/original.webp",
                }
            ],
            "extras": {"private": "value"},
        },
    )
    scene.anna.post("/api/comments", {"recipeId": str(recipe.id), "text": "private comment"})

    answers = [
        scene.bruno.call("GET", f"{CIRCLES}/shares/{scene.shares['anna']}"),
        scene.bruno.call("GET", f"{CIRCLES}/{scene.family}/recipes"),
        scene.bruno.call("GET", f"{CIRCLES}/{scene.family}"),
    ]
    for answer in answers:
        text = answer.text.lower()
        assert str(recipe.id) not in text
        assert recipe.id.hex not in text
        for private in ("private comment", "extras", str(recipe.group_id), str(recipe.household_id)):
            assert private not in text

    # The rewritten links still show the file, through the route that checks access
    detail = answers[0].json()
    listed = next(row for row in answers[1].json()["items"] if row["id"] == scene.shares["anna"])
    for text in (detail["steps"][0]["text"], detail["description"], listed["description"]):
        link = text.split('"')[1]
        assert link == f"{CIRCLES}/shares/{scene.shares['anna']}/assets/card.txt"
        assert scene.bruno.call("GET", link).content == b"grandma's card"


def test_browsers_must_not_keep_shared_files(scene: Scene):
    for path in share_paths(scene.shares["anna"])[1:4]:
        assert scene.bruno.call("GET", path).headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("name", ["..%2F..%2Fimages%2Foriginal.webp", "..%5Cx", "missing.txt", "%2e%2e"])
def test_assets_cannot_leave_the_recipe_folder(scene: Scene, name: str):
    scene.bruno.call("GET", f"{CIRCLES}/shares/{scene.shares['anna']}/assets/{name}", 404)


def test_a_linked_recipe_shows_only_its_name(scene: Scene):
    secret = scene.recipes["secret"]
    scene.anna.call("PATCH", f"/api/recipes/{secret.slug}", json={"description": "nobody may read this"})
    main = scene.anna.recipe(
        "Main dish",
        recipeIngredient=[
            {"quantity": 2, "note": "warm", "referencedRecipe": {"id": str(secret.id), "slug": secret.slug}}
        ],
    )
    share = scene.anna.share(scene.family, main)
    response = scene.bruno.call("GET", f"{CIRCLES}/shares/{share}")
    assert response.json()["ingredients"][0]["display"] == "2 Secret of Anna, warm"
    assert "nobody may read this" not in response.text
    assert str(secret.id) not in response.text
    assert secret.slug not in response.text


def test_a_recipe_given_to_another_owner_follows_its_new_owner(scene: Scene, admin_token):
    """Only the current owner decides: when they are not in the circle, the recipe is not either"""
    group = scene.anna.get("/api/groups/self")
    household = scene.anna.get("/api/households/self")
    created = scene.anna.client.post(
        "/api/admin/users",
        headers=admin_token,
        json={
            "username": f"{scene.anna.user.username}2",
            "fullName": "Second",
            "email": f"2{scene.anna.user.email}",
            "password": "useruser",
            "group": group["name"],
            "household": household["name"],
        },
    ).json()
    recipe = scene.recipes["anna"]
    scene.anna.call("PATCH", f"/api/recipes/{recipe.slug}", json={"userId": created["id"]})
    assert scene.bruno.sees(scene.family) == {"Focaccia of Bruno"}
    assert_hidden(scene.bruno, scene.shares["anna"])


@pytest.mark.parametrize("name", ["anna", "bruno"])
def test_the_rule_alone_hides_a_recipe_when_a_membership_is_gone(scene: Scene, name: str):
    """
    Leaving also deletes the shares. This checks the rule without that help: Bruno's membership disappears, the
    shares stay, and he is still in the other circle.
    """
    with session_context() as session:
        session.execute(
            sa.delete(CircleMember).where(
                CircleMember.circle_id == UUID(scene.family), CircleMember.user_id == scene.bruno.user.user_id
            )
        )
        session.commit()
    viewer = {"anna": scene.bruno, "bruno": scene.anna}[name]
    assert_hidden(viewer, scene.shares[name])
    assert scene.anna.sees(scene.family) == {"Risotto of Anna"}
    assert scene.anna.get(CIRCLES)[0]["recipeCount"] == 1
