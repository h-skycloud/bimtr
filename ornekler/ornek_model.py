"""Kural paketindeki zorunlu bilgileri taşıyan küçük bir IFC 4.3 modeli üretir.

Model anlamsal denetimi göstermek içindir; geometri içermez ve değerler kurgusaldır.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial


def ornek_model(sema: str = "IFC4X3") -> ifcopenshell.file:
    model = ifcopenshell.file(schema=sema)

    def varlik(sinif: str, ad: str, **alanlar: Any) -> Any:
        eleman = ifcopenshell.api.root.create_entity(model, ifc_class=sinif, name=ad)
        for alan, deger in alanlar.items():
            setattr(eleman, alan, deger)
        return eleman

    def ozellikler(eleman: Any, **setler: dict[str, Any]) -> None:
        for ad, degerler in setler.items():
            if ad.startswith("Qto_"):
                nicelik = ifcopenshell.api.pset.add_qto(model, product=eleman, name=ad)
                ifcopenshell.api.pset.edit_qto(model, qto=nicelik, properties=degerler)
            else:
                pset = ifcopenshell.api.pset.add_pset(model, product=eleman, name=ad)
                ifcopenshell.api.pset.edit_pset(model, pset=pset, properties=degerler)

    varlik("IfcProject", "Kurgusal konut")
    arsa = varlik("IfcSite", "101/5", LongName="Kurgusal parsel", ObjectType="Parsel", RefElevation=850.0)
    adres = {"AddressLines": ["Örnek Sokak 1"], "Town": "Örnek İlçe", "Region": "Örnek İl"}
    ozellikler(
        arsa,
        Pset_SiteCommon={"FloorAreaRatio": 0.6, "SiteCoverageRatio": 0.3, "TotalArea": 500.0},
        Pset_Address=adres,
        Pset_LandRegistration={"LandID": "101/5", "LandTitleID": "KURGUSAL"},
        TREpys_ParselOzellikSeti={"TAKS": 0.3, "KAKS": 0.6, "CekmeOn": 5.0, "CekmeYan": 3.0, "CekmeArka": 3.0},
    )
    bina = varlik("IfcBuilding", "A Blok", LongName="Kurgusal konut binası")
    ozellikler(
        bina,
        Pset_BuildingCommon={
            "BuildingID": "KURGUSAL", "IsPermanentID": False, "ConstructionMethod": "Betonarme",
            "FireProtectionClass": "KURGUSAL", "OccupancyType": "Konut",
            "GrossPlannedArea": 150.0, "NetPlannedArea": 120.0,
        },
        Pset_Address={**adres, "PostalBox": "-"},
        Qto_BuildingBaseQuantities={"FootPrintArea": 150.0, "GrossFloorArea": 150.0, "NetFloorArea": 120.0},
    )
    kat = varlik("IfcBuildingStorey", "Zemin Kat")
    ozellikler(
        kat,
        Qto_BuildingStoreyBaseQuantities={"NetFloorArea": 120.0},
        Pset_BuildingStoreyCommon={"ElevationOfSSLRelative": 0.0},
    )
    proje = model.by_type("IfcProject")[0]
    for ust, altlar in ((proje, [arsa]), (arsa, [bina]), (bina, [kat])):
        ifcopenshell.api.aggregate.assign_object(model, products=altlar, relating_object=ust)

    beton = ifcopenshell.api.material.add_material(model, name="Beton_C30")
    duvar = varlik("IfcWall", "Dış duvar", Tag="D-01", PredefinedType="SOLIDWALL")
    ozellikler(duvar, Pset_WallCommon={"IsExternal": True, "FireRating": "KURGUSAL"})
    doseme = varlik("IfcSlab", "Zemin döşemesi", Tag="DS-01", PredefinedType="FLOOR")
    ozellikler(doseme, Pset_SlabCommon={"IsExternal": False, "FireRating": "KURGUSAL"})
    kapi = varlik("IfcDoor", "Giriş kapısı", Tag="K-01", PredefinedType="DOOR")
    ozellikler(kapi, Pset_DoorCommon={"IsExternal": True, "FireRating": "KURGUSAL", "FireExit": True})
    ifcopenshell.api.material.assign_material(model, products=[duvar, doseme], material=beton)
    ifcopenshell.api.spatial.assign_container(model, products=[duvar, doseme, kapi], relating_structure=kat)
    return model


if __name__ == "__main__":
    yol = Path("ornek.ifc")
    ornek_model().write(str(yol))
    print(f"Yazıldı: {yol.resolve()}")
