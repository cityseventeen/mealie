from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa

from mealie.db.db_setup import session_context
from mealie.db.models.circles import Circle, CircleInvitation, CircleMember, CircleShare
from mealie.services.circles.circle_service import CircleService
from tests.utils.factories import random_email, random_string

from .conftest import CIRCLES, Person


def roles(person: Person, circle: str) -> dict[str, str]:
    return {member["userId"]: member["role"] for member in person.get(f"{CIRCLES}/{circle}")["members"]}


def set_role(person: Person, circle: str, member: Person, role: str, status: int = 200) -> None:
    person.call("PUT", f"{CIRCLES}/{circle}/members/{member.id}", status, json={"role": role})


@pytest.fixture
def circle(anna: Person, bruno: Person, carla: Person) -> str:
    """Anna owns it, Bruno is an admin, Carla is a member"""
    circle_id = anna.circle()
    anna.invite(circle_id, bruno)
    anna.invite(circle_id, carla)
    set_role(anna, circle_id, bruno, "admin")
    return circle_id


def test_create_update_and_validate(anna: Person):
    created = anna.post(CIRCLES, {"name": "  Family  ", "description": "Sunday lunch"})
    assert (created["name"], created["role"], created["memberCount"]) == ("Family", "owner", 1)
    path = f"{CIRCLES}/{created['id']}"
    updated = anna.call("PUT", path, json={"name": "Cousins", "description": ""}).json()
    assert (updated["name"], updated["description"]) == ("Cousins", "")
    for name in ("", "   ", "x" * 101):
        anna.call("POST", CIRCLES, 422, json={"name": name})


def test_what_a_member_cannot_do(circle: str, anna: Person, bruno: Person, carla: Person):
    path = f"{CIRCLES}/{circle}"
    carla.call("PUT", path, 403, json={"name": "x"})
    carla.call("DELETE", path, 403)
    carla.get(f"{path}/invitations", 403)
    carla.call("POST", f"{path}/invitations", 403, json={})
    carla.call("DELETE", f"{path}/members/{bruno.id}", 403)
    set_role(carla, circle, carla, "owner", 403)
    share = anna.share(circle, anna.recipe())
    carla.call("DELETE", f"{CIRCLES}/shares/{share}", 403)


def test_what_an_admin_can_and_cannot_do(circle: str, anna: Person, bruno: Person, carla: Person, person):
    path = f"{CIRCLES}/{circle}"
    bruno.call("PUT", path, json={"name": "New name"})
    bruno.call("DELETE", path, 403)
    set_role(bruno, circle, carla, "admin", 403)
    set_role(bruno, circle, bruno, "owner", 403)
    bruno.call("DELETE", f"{path}/members/{anna.id}", 403)

    dario = person()
    bruno.invite(circle, dario)
    set_role(anna, circle, dario, "admin")
    bruno.call("DELETE", f"{path}/members/{dario.id}", 403)

    # Takes a recipe out of the circle, without any power over the recipe itself
    recipe = carla.recipe()
    share = carla.share(circle, recipe)
    bruno.call("DELETE", f"{CIRCLES}/shares/{share}", 204)
    assert carla.get(f"/api/recipes/{recipe.slug}")["id"] == str(recipe.id)
    bruno.call("DELETE", f"{path}/members/{carla.id}")
    assert set(roles(anna, circle)) == {anna.id, bruno.id, dario.id}


def test_there_is_always_one_owner(circle: str, anna: Person, bruno: Person, carla: Person):
    path = f"{CIRCLES}/{circle}"
    assert anna.call("POST", f"{path}/leave", 409).json()["detail"]["code"] == "owner_must_transfer"
    set_role(anna, circle, anna, "member", 409)
    anna.call("DELETE", f"{path}/members/{anna.id}", 409)

    set_role(anna, circle, carla, "owner")
    assert roles(anna, circle) == {anna.id: "admin", bruno.id: "admin", carla.id: "owner"}
    set_role(anna, circle, bruno, "member", 403)
    anna.call("POST", f"{path}/leave", 204)


@pytest.mark.parametrize("role", ["owner", "admin"])
def test_a_request_that_loses_the_race_for_the_ownership_changes_nothing(
    circle: str, anna: Person, bruno: Person, carla: Person, monkeypatch: pytest.MonkeyPatch, role: str
):
    """Anna hands the circle to Bruno while another request of hers, already past the checks, is still running"""
    find_member = CircleService._other_member

    def find_member_and_lose_the_race(*args):
        member = find_member(*args)
        monkeypatch.undo()
        set_role(anna, circle, bruno, "owner")
        return member

    monkeypatch.setattr(CircleService, "_other_member", find_member_and_lose_the_race)
    set_role(anna, circle, carla if role == "owner" else bruno, role, 403)
    assert roles(anna, circle) == {anna.id: "admin", bruno.id: "owner", carla.id: "member"}


def test_the_last_person_who_leaves_deletes_the_circle(anna: Person):
    circle = anna.circle()
    anna.share(circle, anna.recipe())
    anna.call("POST", f"{CIRCLES}/{circle}/invitations", 201, json={})
    anna.call("POST", f"{CIRCLES}/{circle}/leave", 204)
    with session_context() as session:
        for model in (CircleMember, CircleShare, CircleInvitation):
            assert not session.scalar(sa.select(sa.exists().where(model.circle_id == UUID(circle))))
        assert session.get(Circle, UUID(circle)) is None


def test_a_deleted_account_leaves_a_circle_that_still_works(
    circle: str, anna: Person, bruno: Person, carla: Person, admin_token
):
    recipe = anna.recipe("Of a deleted account")
    share = anna.share(circle, recipe)
    response = anna.client.delete(f"/api/admin/users/{anna.id}", headers=admin_token)
    assert response.status_code == 200, response.text

    assert roles(carla, circle) == {bruno.id: "owner", carla.id: "member"}
    assert carla.sees(circle) == set()
    carla.call("GET", f"{CIRCLES}/shares/{share}", 404)
    summary = next(row for row in carla.get(CIRCLES) if row["id"] == circle)
    assert (summary["memberCount"], summary["recipeCount"]) == (2, 0)


def test_invitations_can_be_used_as_often_as_agreed(anna: Person, bruno: Person, carla: Person, person):
    circle = anna.circle()
    path = f"{CIRCLES}/{circle}/invitations"
    token = anna.post(path, {"uses": 2})["token"]
    accept = {"token": token}
    bruno.post(f"{CIRCLES}/invitations/accept", accept, 200)
    # A second click by the same person does not use it up
    bruno.post(f"{CIRCLES}/invitations/accept", accept, 200)
    assert anna.get(path)[0]["usesLeft"] == 1
    carla.post(f"{CIRCLES}/invitations/accept", accept, 200)
    assert anna.get(path) == []
    person().call("POST", f"{CIRCLES}/invitations/accept", 404, json=accept)
    assert set(roles(anna, circle).values()) == {"owner", "member"}


def test_an_invitation_ends_when_it_expires_or_is_revoked(anna: Person, bruno: Person):
    circle = anna.circle()
    path = f"{CIRCLES}/{circle}/invitations"
    expired, revoked = anna.post(path, {"days": 1}), anna.post(path)
    with session_context() as session:
        session.execute(
            sa.update(CircleInvitation)
            .where(CircleInvitation.id == UUID(expired["id"]))
            .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
        session.commit()
    anna.call("DELETE", f"{path}/{revoked['id']}", 204)
    anna.call("DELETE", f"{path}/{uuid4()}", 404)

    for token in (expired["token"], revoked["token"], "invented"):
        for action in ("accept", "preview"):
            bruno.call("POST", f"{CIRCLES}/invitations/{action}", 404, json={"token": token})
    assert anna.get(path) == []


def test_the_token_is_shown_once_and_only_its_hash_is_stored(anna: Person):
    circle = anna.circle()
    created = anna.post(f"{CIRCLES}/{circle}/invitations")
    assert "token" not in anna.get(f"{CIRCLES}/{circle}/invitations")[0]
    with session_context() as session:
        invitation = session.get(CircleInvitation, UUID(created["id"]))
        assert invitation and created["token"] not in invitation.token_hash


@pytest.mark.parametrize("data", [{"days": 0}, {"days": 31}, {"uses": 0}, {"uses": 51}])
def test_invitation_limits(anna: Person, data: dict):
    anna.call("POST", f"{CIRCLES}/{anna.circle()}/invitations", 422, json=data)


def test_invitations_end_with_the_right_to_invite(circle: str, anna: Person, bruno: Person, person):
    path = f"{CIRCLES}/{circle}/invitations"
    first = bruno.post(path)["token"]
    set_role(anna, circle, bruno, "member")
    set_role(anna, circle, bruno, "admin")
    second = bruno.post(path)["token"]
    anna.call("DELETE", f"{CIRCLES}/{circle}/members/{bruno.id}")
    for token in (first, second):
        person().call("POST", f"{CIRCLES}/invitations/accept", 404, json={"token": token})


# =======================================================================
# Joining without an account


def registration(token: str) -> dict:
    name = random_string().lower()
    return {
        "token": token,
        "username": name,
        "fullName": "New Person",
        "email": random_email(),
        "password": "a-long-password",
    }


def test_a_new_person_gets_a_private_group_of_their_own(anna: Person):
    circle = anna.circle("Family")
    anna.share(circle, anna.recipe("Shared"))
    token = anna.post(f"{CIRCLES}/{circle}/invitations")["token"]
    client = anna.client
    client.cookies.clear()

    preview = client.post(f"{CIRCLES}/invitations/preview", json={"token": token}).json()
    assert (preview["circleName"], preview["invitedBy"]) == ("Family", anna.user.full_name)
    assert preview["canRegister"]

    data = registration(token)
    response = client.post(f"{CIRCLES}/invitations/register", json=data)
    assert response.status_code == 201, response.text
    # The invitation was for one person
    assert client.post(f"{CIRCLES}/invitations/register", json=registration(token)).status_code == 404

    login = client.post("/api/auth/token", data={"username": data["username"], "password": data["password"]})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    client.cookies.clear()
    me = client.get("/api/users/self", headers=headers).json()
    group = client.get("/api/groups/self", headers=headers).json()
    members = client.get("/api/groups/members", headers=headers).json()["items"]
    assert me["groupId"] != anna.user.group_id
    assert not me["admin"]
    assert group["preferences"]["privateGroup"]
    assert client.get("/api/households/self", headers=headers).json()["preferences"]["privateHousehold"]
    assert [member["username"] for member in members] == [data["username"]]
    recipes = client.get(f"{CIRCLES}/{circle}/recipes", headers=headers).json()["items"]
    assert [recipe["name"] for recipe in recipes] == ["Shared"]


def test_a_failed_registration_gives_the_invitation_back(anna: Person):
    circle = anna.circle()
    token = anna.post(f"{CIRCLES}/{circle}/invitations")["token"]
    taken = {**registration(token), "username": anna.user.username}
    assert anna.client.post(f"{CIRCLES}/invitations/register", json=taken).status_code == 409
    short = {**registration(token), "password": "short"}
    assert anna.client.post(f"{CIRCLES}/invitations/register", json=short).status_code == 422
    assert anna.get(f"{CIRCLES}/{circle}/invitations")[0]["usesLeft"] == 1
    assert anna.client.post(f"{CIRCLES}/invitations/register", json=registration(token)).status_code == 201


def test_only_people_who_may_invite_to_mealie_can_open_it_to_new_accounts(anna: Person, bruno: Person, admin_token):
    circle = anna.circle()
    anna.invite(circle, bruno)
    set_role(anna, circle, bruno, "admin")
    data = bruno.client.get(f"/api/admin/users/{bruno.id}", headers=admin_token).json()
    bruno.client.put(f"/api/admin/users/{bruno.id}", headers=admin_token, json={**data, "canInvite": False})

    token = bruno.post(f"{CIRCLES}/{circle}/invitations")["token"]
    preview = bruno.client.post(f"{CIRCLES}/invitations/preview", json={"token": token}).json()
    assert not preview["canRegister"]
    assert bruno.client.post(f"{CIRCLES}/invitations/register", json=registration(token)).status_code == 403
