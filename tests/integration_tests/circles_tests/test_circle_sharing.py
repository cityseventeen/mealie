import filecmp
from uuid import uuid4

from mealie.schema.recipe.recipe import RecipeOut
from mealie.schema.recipe.recipe_image_types import RecipeImageTypes

from .conftest import CIRCLES, Person
from .test_circle_visibility import add_files


def test_only_the_owner_shares_and_only_in_their_circles(anna: Person, bruno: Person, h2_user, unique_user):
    circle, foreign = anna.circle(), bruno.circle()
    recipe = anna.recipe()
    first = anna.share(circle, recipe)
    assert anna.share(circle, recipe) == first

    anna.call("POST", f"{CIRCLES}/{foreign}/shares", 404, json={"recipeId": str(recipe.id)})
    bruno.call("POST", f"{CIRCLES}/{foreign}/shares", 404, json={"recipeId": str(recipe.id)})
    anna.call("POST", f"{CIRCLES}/{circle}/shares", 404, json={"recipeId": str(uuid4())})

    # Someone in the same group can read the recipe in Mealie, but can't share it
    owner, roommate = Person(unique_user, anna.client), Person(h2_user, anna.client)
    recipe = owner.recipe()
    assert roommate.get(f"/api/recipes/{recipe.slug}")["id"] == str(recipe.id)
    roommate.call("POST", f"{CIRCLES}/{roommate.circle()}/shares", 403, json={"recipeId": str(recipe.id)})
    assert roommate.get(f"{CIRCLES}/recipes/{recipe.id}") == {"canShare": False, "shares": [], "copiedFrom": None}


def test_the_owner_sees_with_whom_a_recipe_is_shared(anna: Person, bruno: Person):
    family, friends = anna.circle("Family"), anna.circle("Friends")
    anna.invite(family, bruno)
    recipe = anna.recipe()
    path = f"{CIRCLES}/recipes/{recipe.id}"
    assert anna.get(path) == {"canShare": True, "shares": [], "copiedFrom": None}
    anna.share(family, recipe)
    share = anna.share(friends, recipe)
    assert [(row["circleName"], row["memberCount"]) for row in anna.get(path)["shares"]] == [
        ("Family", 2),
        ("Friends", 1),
    ]
    anna.call("DELETE", f"{CIRCLES}/shares/{share}", 204)
    assert [row["circleName"] for row in anna.get(path)["shares"]] == ["Family"]
    bruno.get(path, 404)


def test_edits_by_the_owner_show_up_because_a_share_is_a_link(anna: Person, bruno: Person):
    circle = anna.circle()
    anna.invite(circle, bruno)
    recipe = anna.recipe("Before")
    share = anna.share(circle, recipe)
    anna.call("PATCH", f"/api/recipes/{recipe.slug}", json={"name": "After"})
    assert bruno.sees(circle) == {"After"}
    assert bruno.get(f"{CIRCLES}/shares/{share}")["name"] == "After"


def test_a_recipe_without_a_description_can_be_listed_opened_and_copied(anna: Person, bruno: Person):
    circle = anna.circle()
    anna.invite(circle, bruno)
    recipe = anna.recipe("Plain", description=None)
    assert recipe.description is None
    share = anna.share(circle, recipe)
    assert bruno.sees(circle) == {"Plain"}
    assert bruno.get(f"{CIRCLES}/shares/{share}")["description"] == ""
    assert bruno.post(f"{CIRCLES}/shares/{share}/copy", status=200)["created"]


def test_pages_are_sorted_by_name(anna: Person):
    circle = anna.circle()
    for name in ("Pear", "apple", "Fig"):
        anna.share(circle, anna.recipe(name))
    first = anna.get(f"{CIRCLES}/{circle}/recipes?perPage=2&page=1")
    second = anna.get(f"{CIRCLES}/{circle}/recipes?perPage=2&page=2")
    assert (first["total"], first["total_pages"]) == (3, 2)
    assert {row["name"] for row in first["items"] + second["items"]} == {"Pear", "apple", "Fig"}
    anna.call("GET", f"{CIRCLES}/{circle}/recipes?perPage=101", 422)


def full_recipe(person: Person) -> RecipeOut:
    unit = person.post("/api/units", {"name": "pinch", "abbreviation": "pn"})
    food = person.post("/api/foods", {"name": "saffron", "pluralName": "saffrons"})
    substitute = person.post("/api/foods", {"name": "turmeric"})
    saffron, tip = str(uuid4()), str(uuid4())
    recipe = person.recipe(
        "Risotto",
        description="Yellow",
        orgURL="https://example.com/risotto",
        recipeServings=4,
        prepTimeSeconds=600,
        performTime="a while",
        tags=[{"name": "winter"}],
        recipeCategory=[{"name": "First courses"}],
        tools=[{"name": "Pot"}],
        extras={"private": "x"},
        nutrition={"calories": "400"},
        notes=[{"title": "Tip", "text": "Rest it", "referenceId": tip}],
        recipeIngredient=[
            {
                "title": "Base",
                "quantity": 2,
                "unit": unit,
                "food": food,
                "note": "fresh",
                "substitutions": [{"substituteFoodId": substitute["id"], "note": "half"}],
                "referenceId": saffron,
            },
            {"note": "salt"},
        ],
        recipeInstructions=[
            {
                "title": "Start",
                "summary": "Toast",
                "text": "Toast the rice",
                "ingredientReferences": [{"referenceId": saffron}],
                "noteReferences": [{"referenceId": tip}],
            }
        ],
    )
    add_files(person, recipe)
    text = f"See /api/media/recipes/{recipe.id}/assets/card.txt"
    person.call("PATCH", f"/api/recipes/{recipe.slug}", json={"description": text})
    return RecipeOut.model_validate(person.get(f"/api/recipes/{recipe.slug}"))


def test_a_copy_is_complete_independent_and_remembers_the_original(anna: Person, bruno: Person):
    circle = anna.circle("Family")
    anna.invite(circle, bruno)
    original = full_recipe(anna)
    share = anna.share(circle, original)
    shared = bruno.get(f"{CIRCLES}/shares/{share}")
    assert shared["ingredients"][0]["display"] == "2 pinch saffron fresh"
    assert shared["ingredients"][0]["substitutions"][0]["substituteFood"]["name"] == "turmeric"
    assert shared["myRecipe"] is None

    result = bruno.post(f"{CIRCLES}/shares/{share}/copy", status=200)
    assert result == {"slug": "risotto", "created": True}
    copy = RecipeOut.model_validate(bruno.get("/api/recipes/risotto"))

    assert copy.id != original.id
    assert (str(copy.user_id), str(copy.group_id)) == (bruno.id, bruno.user.group_id)
    assert copy.org_url == "https://example.com/risotto"
    assert (copy.recipe_servings, copy.prep_time_seconds, copy.perform_time) == (4, 600, "a while")
    assert [tag.name.lower() for tag in copy.tags] == ["winter"]
    assert {str(row.group_id) for row in (*copy.tags, *copy.recipe_category, *copy.tools)} == {bruno.user.group_id}
    assert copy.nutrition.calories == "400"
    assert copy.extras == {}
    assert [(step.title, step.summary, step.text) for step in copy.recipe_instructions] == [
        ("Start", "Toast", "Toast the rice")
    ]
    first, second = copy.recipe_ingredient
    assert (first.title, first.display, second.display) == ("Base", "2 pinch saffron fresh", "salt")
    assert first.substitutions[0].note == "turmeric, half"
    assert first.food and first.unit
    assert bruno.get(f"/api/foods/{first.food.id}")["name"] == "saffron"
    assert first.food.id != original.recipe_ingredient[0].food.id

    # The step still points to its ingredient and its note
    step = copy.recipe_instructions[0]
    assert [ref.reference_id for ref in step.ingredient_references] == [first.reference_id]
    assert [ref.reference_id for ref in step.note_references] == [copy.notes[0].reference_id]

    # Files are copied, and links inside the text point to them
    assert copy.description == f"See /api/media/recipes/{copy.id}/assets/card.txt"
    for image in RecipeImageTypes:
        assert filecmp.cmp(original.image_dir / image.value, copy.image_dir / image.value, shallow=False)
    assert copy.image
    assert [asset.file_name for asset in copy.assets] == ["card.txt"]
    assert (copy.asset_dir / "card.txt").read_bytes() == b"grandma's card"

    origin = bruno.get(f"{CIRCLES}/recipes/{copy.id}")["copiedFrom"]
    assert (origin["name"], origin["owner"], origin["circle"]) == ("Risotto", anna.user.full_name, "Family")

    # A second click returns the same copy
    assert bruno.post(f"{CIRCLES}/shares/{share}/copy", status=200) == {"slug": "risotto", "created": False}
    assert bruno.get(f"{CIRCLES}/shares/{share}")["myRecipe"] == "risotto"
    anna.call("POST", f"{CIRCLES}/shares/{share}/copy", 403)

    # Neither side changes the other
    bruno.call("PATCH", "/api/recipes/risotto", json={"description": "mine"})
    assert anna.get(f"/api/recipes/{original.slug}")["description"] == original.description

    # The copy and the memory of its origin outlive the circle and the original
    anna.call("DELETE", f"{CIRCLES}/{circle}", 204)
    anna.call("DELETE", f"/api/recipes/{original.slug}")
    assert bruno.get("/api/recipes/risotto")["description"] == "mine"
    assert bruno.get(f"{CIRCLES}/recipes/{copy.id}")["copiedFrom"]["owner"] == anna.user.full_name


def test_a_copy_of_a_linked_recipe_keeps_only_the_name(anna: Person, bruno: Person):
    circle = anna.circle()
    anna.invite(circle, bruno)
    sauce = anna.recipe("Sauce")
    main = anna.recipe(
        "Pasta", recipeIngredient=[{"quantity": 1, "referencedRecipe": {"id": str(sauce.id), "slug": sauce.slug}}]
    )
    bruno.post(f"{CIRCLES}/shares/{anna.share(circle, main)}/copy", status=200)
    ingredient = bruno.get("/api/recipes/pasta")["recipeIngredient"][0]
    assert (ingredient["display"], ingredient["referencedRecipe"], ingredient["food"]) == ("1 Sauce", None, None)
    bruno.get(f"/api/recipes/{sauce.id}", 404)


def test_a_copy_can_be_deleted_and_saved_again(anna: Person, bruno: Person):
    circle = anna.circle()
    anna.invite(circle, bruno)
    share = anna.share(circle, anna.recipe("Soup"))
    bruno.post(f"{CIRCLES}/shares/{share}/copy", status=200)
    bruno.call("DELETE", "/api/recipes/soup")
    assert bruno.get(f"{CIRCLES}/shares/{share}")["myRecipe"] is None
    assert bruno.post(f"{CIRCLES}/shares/{share}/copy", status=200)["created"]
