import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.test import Client

from academy.models import Lesson, Mundo

client = Client()

checks = []


def check(name, response, expected_status=200):
    ok = response.status_code == expected_status
    checks.append((name, response.status_code, ok))
    print(f"{name}: {response.status_code} {'OK' if ok else 'FAIL'}")


check("home", client.get("/"))
check("login page", client.get("/accounts/login/"))
check("academy", client.get("/academy/"))

ok = client.login(username="demo@example.com", password="Demo12345!")
print("login:", ok)

check("calculators", client.get("/tools/"))
check("calculator cfm", client.get("/tools/cfm-requerido/"))
check("calculator refrigerant", client.get("/tools/carga-refrigerante/"))
check("retired parts redirect", client.get("/parts/"), expected_status=302)
check("diagnosis form", client.get("/diagnosis/"))

check("dashboard", client.get("/dashboard/"))

resp = client.post("/tools/cfm-requerido/", {"btu_h": "12000", "delta_t_f": "20"})
check("calculator cfm post", resp)
if resp.status_code == 200:
    body = resp.content.decode()
    print("cfm result present:", "555,6" in body)

resp = client.post(
    "/diagnosis/",
    {
        "equipment_brand": "Carrier",
        "equipment_model": "50XD",
        "refrigerant": "R-410A",
        "system_type": "commercial",
        "symptoms": ["no_enfria"],
        "suction_temp_f": "55",
        "discharge_temp_f": "180",
        "notes": "Prueba de humo",
    },
)
check("diagnosis post", resp)
if resp.status_code == 200:
    body = resp.content.decode()
    print("checklist present:", "Pasos de verificación" in body)

mundo = Mundo.objects.order_by("order").first()
lesson = Lesson.objects.filter(mundo=mundo, published=True).first()
if mundo and lesson:
    check("academy mundo", client.get(f"/academy/{mundo.slug}/"))
    check("academy lesson", client.get(f"/academy/{mundo.slug}/leccion/{lesson.id}/"))

failed = [c for c in checks if not c[2]]
print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
if failed:
    raise SystemExit(1)
