#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Sistema de inventario, menú y ventas para un negocio de alimentos y bebidas.

Características:
- Grupos de inventario: crear, renombrar y eliminar.
- Insumos: alta, edición, reabastecimiento, ajuste y eliminación.
- Cálculo automático del costo unitario.
- Productos separados en bebidas y alimentos.
- Recetas asociadas a insumos del inventario.
- Cálculo dinámico del costo de producción.
- Registro de ventas y descuento automático de existencias.
- Historial de ventas.
- Persistencia local en un archivo JSON.

No requiere librerías externas.
Compatible con Python 3.10 o superior.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Iterable, Optional


ARCHIVO_DATOS = Path(__file__).with_name("datos_cafeteria.json")
CATEGORIAS = {
    "bebida": "Bebidas",
    "alimento": "Alimentos",
}
CENTAVOS = Decimal("0.01")


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def nuevo_id() -> str:
    return uuid.uuid4().hex


def a_decimal(valor: Any, default: str = "0") -> Decimal:
    try:
        return Decimal(str(valor))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(default)


def serializar_decimal(valor: Decimal) -> str:
    return format(valor, "f")


def formato_moneda(valor: Decimal) -> str:
    valor = valor.quantize(CENTAVOS, rounding=ROUND_HALF_UP)
    return f"${valor:,.2f}"


def formato_cantidad(valor: Decimal) -> str:
    texto = format(valor.normalize(), "f")
    return "0" if texto in {"-0", ""} else texto


def pausa() -> None:
    input("\nPresiona Enter para continuar...")


def limpiar_pantalla() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def encabezado(titulo: str) -> None:
    limpiar_pantalla()
    print("=" * 76)
    print(titulo.center(76))
    print("=" * 76)


def leer_texto(
    mensaje: str,
    *,
    obligatorio: bool = True,
    valor_actual: Optional[str] = None,
) -> str:
    while True:
        sufijo = f" [{valor_actual}]" if valor_actual is not None else ""
        valor = input(f"{mensaje}{sufijo}: ").strip()

        if not valor and valor_actual is not None:
            return valor_actual
        if valor or not obligatorio:
            return valor

        print("El valor no puede quedar vacío.")


def leer_decimal(
    mensaje: str,
    *,
    minimo: Optional[Decimal] = None,
    permitir_vacio: bool = False,
    valor_actual: Optional[Decimal] = None,
) -> Optional[Decimal]:
    while True:
        sufijo = (
            f" [{formato_cantidad(valor_actual)}]"
            if valor_actual is not None
            else ""
        )
        texto = input(f"{mensaje}{sufijo}: ").strip().replace(",", "")

        if not texto and permitir_vacio:
            return valor_actual

        try:
            valor = Decimal(texto)
        except InvalidOperation:
            print("Ingresa un número válido.")
            continue

        if minimo is not None and valor < minimo:
            print(f"El valor debe ser mayor o igual a {formato_cantidad(minimo)}.")
            continue

        return valor


def leer_entero(
    mensaje: str,
    *,
    minimo: Optional[int] = None,
    maximo: Optional[int] = None,
    permitir_vacio: bool = False,
) -> Optional[int]:
    while True:
        texto = input(f"{mensaje}: ").strip()

        if not texto and permitir_vacio:
            return None

        try:
            valor = int(texto)
        except ValueError:
            print("Ingresa un número entero válido.")
            continue

        if minimo is not None and valor < minimo:
            print(f"El valor mínimo es {minimo}.")
            continue
        if maximo is not None and valor > maximo:
            print(f"El valor máximo es {maximo}.")
            continue

        return valor


def confirmar(mensaje: str) -> bool:
    while True:
        respuesta = input(f"{mensaje} [s/n]: ").strip().lower()
        if respuesta in {"s", "si", "sí"}:
            return True
        if respuesta in {"n", "no"}:
            return False
        print("Responde con 's' o 'n'.")


def imprimir_tabla(encabezados: list[str], filas: Iterable[Iterable[Any]]) -> None:
    filas_texto = [[str(celda) for celda in fila] for fila in filas]

    if not filas_texto:
        print("\nNo hay información registrada.")
        return

    anchos = [len(encabezado) for encabezado in encabezados]
    for fila in filas_texto:
        for indice, celda in enumerate(fila):
            anchos[indice] = max(anchos[indice], len(celda))

    separador = "+-" + "-+-".join("-" * ancho for ancho in anchos) + "-+"
    formato = "| " + " | ".join(f"{{:<{ancho}}}" for ancho in anchos) + " |"

    print(separador)
    print(formato.format(*encabezados))
    print(separador)
    for fila in filas_texto:
        print(formato.format(*fila))
    print(separador)


# ---------------------------------------------------------------------------
# Persistencia
# ---------------------------------------------------------------------------

class AlmacenDatos:
    def __init__(self, ruta: Path = ARCHIVO_DATOS) -> None:
        self.ruta = ruta
        self.datos = self._estructura_inicial()
        self.cargar()

    @staticmethod
    def _estructura_inicial() -> dict[str, Any]:
        return {
            "version": 1,
            "grupos_inventario": {},
            "productos": {
                "bebida": {},
                "alimento": {},
            },
            "ventas": [],
        }

    def cargar(self) -> None:
        if not self.ruta.exists():
            self.guardar()
            return

        try:
            with self.ruta.open("r", encoding="utf-8") as archivo:
                datos = json.load(archivo)

            if not isinstance(datos, dict):
                raise ValueError("La raíz del archivo no es un objeto JSON.")

            datos.setdefault("version", 1)
            datos.setdefault("grupos_inventario", {})
            datos.setdefault("productos", {})
            datos["productos"].setdefault("bebida", {})
            datos["productos"].setdefault("alimento", {})
            datos.setdefault("ventas", [])
            self.datos = datos

        except (json.JSONDecodeError, OSError, ValueError) as error:
            marca = datetime.now().strftime("%Y%m%d_%H%M%S")
            respaldo = self.ruta.with_name(f"{self.ruta.stem}_dañado_{marca}.json")
            try:
                shutil.copy2(self.ruta, respaldo)
            except OSError:
                respaldo = None

            self.datos = self._estructura_inicial()
            self.guardar()
            print("\nADVERTENCIA: No fue posible leer el archivo de datos.")
            print(f"Motivo: {error}")
            if respaldo:
                print(f"Se creó un respaldo en: {respaldo}")

    def guardar(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.ruta.with_suffix(self.ruta.suffix + ".tmp")

        with temporal.open("w", encoding="utf-8") as archivo:
            json.dump(
                self.datos,
                archivo,
                ensure_ascii=False,
                indent=2,
                sort_keys=False,
            )

        os.replace(temporal, self.ruta)


# ---------------------------------------------------------------------------
# Sistema principal
# ---------------------------------------------------------------------------

class SistemaCafeteria:
    def __init__(self, almacen: Optional[AlmacenDatos] = None) -> None:
        self.almacen = almacen or AlmacenDatos()
        self.datos = self.almacen.datos

    # --------------------------- Búsquedas ---------------------------------

    def obtener_grupos_ordenados(self) -> list[tuple[str, dict[str, Any]]]:
        return sorted(
            self.datos["grupos_inventario"].items(),
            key=lambda item: item[1]["nombre"].casefold(),
        )

    def obtener_insumos(self) -> list[dict[str, Any]]:
        resultado: list[dict[str, Any]] = []

        for grupo_id, grupo in self.obtener_grupos_ordenados():
            insumos = sorted(
                grupo.get("insumos", {}).items(),
                key=lambda item: item[1]["nombre"].casefold(),
            )
            for insumo_id, insumo in insumos:
                resultado.append(
                    {
                        "grupo_id": grupo_id,
                        "grupo_nombre": grupo["nombre"],
                        "insumo_id": insumo_id,
                        "insumo": insumo,
                    }
                )

        return resultado

    def buscar_insumo(
        self, insumo_id: str
    ) -> Optional[tuple[str, dict[str, Any], dict[str, Any]]]:
        for grupo_id, grupo in self.datos["grupos_inventario"].items():
            insumo = grupo.get("insumos", {}).get(insumo_id)
            if insumo is not None:
                return grupo_id, grupo, insumo
        return None

    def costo_unitario_insumo(self, insumo: dict[str, Any]) -> Decimal:
        costo = a_decimal(insumo.get("costo_compra"))
        cantidad = a_decimal(insumo.get("cantidad_compra"))

        if cantidad <= 0:
            return Decimal("0")
        return costo / cantidad

    def costo_producto(self, producto: dict[str, Any]) -> Optional[Decimal]:
        total = Decimal("0")

        for ingrediente in producto.get("ingredientes", []):
            encontrado = self.buscar_insumo(ingrediente["insumo_id"])
            if encontrado is None:
                return None

            _, _, insumo = encontrado
            cantidad = a_decimal(ingrediente["cantidad"])
            total += cantidad * self.costo_unitario_insumo(insumo)

        return total

    def usos_del_insumo(self, insumo_id: str) -> list[str]:
        usos: list[str] = []
        for categoria, productos in self.datos["productos"].items():
            for producto in productos.values():
                if any(
                    ingrediente["insumo_id"] == insumo_id
                    for ingrediente in producto.get("ingredientes", [])
                ):
                    usos.append(f"{CATEGORIAS[categoria]} / {producto['nombre']}")
        return usos

    # --------------------------- Selecciones -------------------------------

    def seleccionar_grupo(self) -> Optional[tuple[str, dict[str, Any]]]:
        grupos = self.obtener_grupos_ordenados()
        if not grupos:
            print("\nNo existen grupos de inventario.")
            return None

        print()
        for indice, (_, grupo) in enumerate(grupos, start=1):
            print(f"{indice}. {grupo['nombre']}")

        opcion = leer_entero(
            "Selecciona un grupo (0 para cancelar)",
            minimo=0,
            maximo=len(grupos),
        )
        if opcion == 0:
            return None
        return grupos[opcion - 1]

    def seleccionar_insumo_de_grupo(
        self, grupo: dict[str, Any]
    ) -> Optional[tuple[str, dict[str, Any]]]:
        insumos = sorted(
            grupo.get("insumos", {}).items(),
            key=lambda item: item[1]["nombre"].casefold(),
        )

        if not insumos:
            print("\nEl grupo no contiene insumos.")
            return None

        print()
        for indice, (_, insumo) in enumerate(insumos, start=1):
            existencia = formato_cantidad(a_decimal(insumo["existencia"]))
            print(
                f"{indice}. {insumo['nombre']} "
                f"({existencia} {insumo['unidad']})"
            )

        opcion = leer_entero(
            "Selecciona un insumo (0 para cancelar)",
            minimo=0,
            maximo=len(insumos),
        )
        if opcion == 0:
            return None
        return insumos[opcion - 1]

    def seleccionar_insumo_general(self) -> Optional[dict[str, Any]]:
        insumos = self.obtener_insumos()
        if not insumos:
            print("\nNo existen insumos registrados.")
            return None

        filas = []
        for indice, registro in enumerate(insumos, start=1):
            insumo = registro["insumo"]
            filas.append(
                [
                    indice,
                    registro["grupo_nombre"],
                    insumo["nombre"],
                    f"{formato_cantidad(a_decimal(insumo['existencia']))} "
                    f"{insumo['unidad']}",
                    formato_moneda(self.costo_unitario_insumo(insumo)),
                ]
            )

        print()
        imprimir_tabla(
            ["#", "Grupo", "Insumo", "Existencia", "Costo unitario"],
            filas,
        )

        opcion = leer_entero(
            "Selecciona un insumo (0 para cancelar)",
            minimo=0,
            maximo=len(insumos),
        )
        if opcion == 0:
            return None
        return insumos[opcion - 1]

    def seleccionar_categoria(self) -> Optional[str]:
        print("\n1. Bebidas")
        print("2. Alimentos")
        print("0. Cancelar")

        opcion = leer_entero("Selecciona una categoría", minimo=0, maximo=2)
        return {1: "bebida", 2: "alimento"}.get(opcion)

    def seleccionar_producto(
        self, categoria: str
    ) -> Optional[tuple[str, dict[str, Any]]]:
        productos = sorted(
            self.datos["productos"][categoria].items(),
            key=lambda item: item[1]["nombre"].casefold(),
        )

        if not productos:
            print(f"\nNo hay productos en {CATEGORIAS[categoria].lower()}.")
            return None

        filas = []
        for indice, (_, producto) in enumerate(productos, start=1):
            costo = self.costo_producto(producto)
            filas.append(
                [
                    indice,
                    producto["nombre"],
                    formato_moneda(costo) if costo is not None else "No disponible",
                    len(producto.get("ingredientes", [])),
                ]
            )

        print()
        imprimir_tabla(
            ["#", "Producto", "Costo de producción", "Insumos"],
            filas,
        )

        opcion = leer_entero(
            "Selecciona un producto (0 para cancelar)",
            minimo=0,
            maximo=len(productos),
        )
        if opcion == 0:
            return None
        return productos[opcion - 1]

    # --------------------------- Inventario --------------------------------

    def menu_inventario(self) -> None:
        while True:
            encabezado("INVENTARIO")
            print("1. Crear grupo")
            print("2. Administrar grupo")
            print("3. Listar grupo")
            print("4. Eliminar grupo")
            print("5. Renombrar grupo")
            print("6. Lista general")
            print("0. Volver al menú principal")

            opcion = leer_entero("Selecciona una opción", minimo=0, maximo=6)

            if opcion == 0:
                return
            if opcion == 1:
                self.crear_grupo()
            elif opcion == 2:
                self.administrar_grupo()
            elif opcion == 3:
                self.listar_grupo()
            elif opcion == 4:
                self.eliminar_grupo()
            elif opcion == 5:
                self.renombrar_grupo()
            elif opcion == 6:
                self.listar_inventario_general()

    def crear_grupo(self) -> None:
        encabezado("CREAR GRUPO")
        nombre = leer_texto("Nombre del grupo")

        if any(
            grupo["nombre"].casefold() == nombre.casefold()
            for grupo in self.datos["grupos_inventario"].values()
        ):
            print("\nYa existe un grupo con ese nombre.")
            pausa()
            return

        grupo_id = nuevo_id()
        grupo = {
            "nombre": nombre,
            "insumos": {},
        }
        self.datos["grupos_inventario"][grupo_id] = grupo
        self.almacen.guardar()

        print(f"\nGrupo '{nombre}' creado correctamente.")

        if confirmar("¿Deseamos registrar un insumo en este grupo ahora?"):
            while True:
                registrado = self.agregar_insumo(
                    grupo,
                    pausar_al_final=False,
                )

                if not registrado:
                    break

                if not confirmar("¿Deseamos registrar otro insumo en el grupo?"):
                    break

        print("\nEl registro del grupo ha finalizado.")
        pausa()

    def renombrar_grupo(self) -> None:
        encabezado("RENOMBRAR GRUPO")
        seleccionado = self.seleccionar_grupo()
        if seleccionado is None:
            pausa()
            return

        grupo_id, grupo = seleccionado
        nuevo_nombre = leer_texto(
            "Nuevo nombre",
            valor_actual=grupo["nombre"],
        )

        if any(
            otro_id != grupo_id
            and otro_grupo["nombre"].casefold() == nuevo_nombre.casefold()
            for otro_id, otro_grupo in self.datos["grupos_inventario"].items()
        ):
            print("\nYa existe otro grupo con ese nombre.")
            pausa()
            return

        grupo["nombre"] = nuevo_nombre
        self.almacen.guardar()
        print("\nGrupo actualizado correctamente.")
        pausa()

    def eliminar_grupo(self) -> None:
        encabezado("ELIMINAR GRUPO")
        seleccionado = self.seleccionar_grupo()
        if seleccionado is None:
            pausa()
            return

        grupo_id, grupo = seleccionado
        usos: list[str] = []

        for insumo_id in grupo.get("insumos", {}):
            usos.extend(self.usos_del_insumo(insumo_id))

        if usos:
            print("\nNo podemos eliminar el grupo porque contiene insumos usados en:")
            for uso in sorted(set(usos)):
                print(f"- {uso}")
            print("\nPrimero debemos editar o eliminar esas recetas.")
            pausa()
            return

        cantidad_insumos = len(grupo.get("insumos", {}))
        mensaje = (
            f"¿Eliminar el grupo '{grupo['nombre']}' y sus "
            f"{cantidad_insumos} insumo(s)?"
        )
        if confirmar(mensaje):
            del self.datos["grupos_inventario"][grupo_id]
            self.almacen.guardar()
            print("\nGrupo eliminado.")
        else:
            print("\nOperación cancelada.")
        pausa()

    def administrar_grupo(self) -> None:
        encabezado("ADMINISTRAR GRUPO")
        seleccionado = self.seleccionar_grupo()
        if seleccionado is None:
            pausa()
            return

        grupo_id, grupo = seleccionado

        while True:
            encabezado(f"ADMINISTRAR GRUPO: {grupo['nombre'].upper()}")
            print("1. Agregar insumo")
            print("2. Editar insumo")
            print("3. Reabastecer insumo")
            print("4. Ajustar existencia")
            print("5. Eliminar insumo")
            print("6. Imprimir lista del grupo")
            print("0. Volver")

            opcion = leer_entero("Selecciona una opción", minimo=0, maximo=6)

            if opcion == 0:
                return
            if opcion == 1:
                self.agregar_insumo(grupo)
            elif opcion == 2:
                self.editar_insumo(grupo)
            elif opcion == 3:
                self.reabastecer_insumo(grupo)
            elif opcion == 4:
                self.ajustar_existencia(grupo)
            elif opcion == 5:
                self.eliminar_insumo(grupo)
            elif opcion == 6:
                self.imprimir_grupo(grupo)
                pausa()

    def agregar_insumo(
        self,
        grupo: dict[str, Any],
        *,
        pausar_al_final: bool = True,
    ) -> bool:
        encabezado(f"AGREGAR INSUMO A {grupo['nombre'].upper()}")
        nombre = leer_texto("Nombre del insumo")

        if any(
            insumo["nombre"].casefold() == nombre.casefold()
            for insumo in grupo.get("insumos", {}).values()
        ):
            print("\nYa existe un insumo con ese nombre dentro del grupo.")
            if pausar_al_final:
                pausa()
            return False

        unidad = leer_texto(
            "Unidad de control (pieza, g, kg, ml, litro, etc.)"
        )
        costo_compra = leer_decimal(
            "Costo total de la presentación comprada",
            minimo=Decimal("0"),
        )
        cantidad_compra = leer_decimal(
            f"Cantidad de {unidad} que contiene la presentación",
            minimo=Decimal("0.000001"),
        )

        assert costo_compra is not None
        assert cantidad_compra is not None

        insumo_id = nuevo_id()
        grupo.setdefault("insumos", {})[insumo_id] = {
            "nombre": nombre,
            "unidad": unidad,
            "costo_compra": serializar_decimal(costo_compra),
            "cantidad_compra": serializar_decimal(cantidad_compra),
            "existencia": serializar_decimal(cantidad_compra),
        }

        self.almacen.guardar()
        costo_unitario = costo_compra / cantidad_compra

        print("\nInsumo registrado correctamente.")
        print(f"Costo unitario: {formato_moneda(costo_unitario)} por {unidad}")

        if pausar_al_final:
            pausa()

        return True

    def editar_insumo(self, grupo: dict[str, Any]) -> None:
        encabezado(f"EDITAR INSUMO DE {grupo['nombre'].upper()}")
        seleccionado = self.seleccionar_insumo_de_grupo(grupo)
        if seleccionado is None:
            pausa()
            return

        insumo_id, insumo = seleccionado
        nombre = leer_texto("Nombre", valor_actual=insumo["nombre"])

        if any(
            otro_id != insumo_id
            and otro["nombre"].casefold() == nombre.casefold()
            for otro_id, otro in grupo["insumos"].items()
        ):
            print("\nYa existe otro insumo con ese nombre dentro del grupo.")
            pausa()
            return

        unidad = leer_texto("Unidad de control", valor_actual=insumo["unidad"])
        costo_actual = a_decimal(insumo["costo_compra"])
        cantidad_actual = a_decimal(insumo["cantidad_compra"])

        costo_compra = leer_decimal(
            "Costo total de la presentación",
            minimo=Decimal("0"),
            permitir_vacio=True,
            valor_actual=costo_actual,
        )
        cantidad_compra = leer_decimal(
            f"Cantidad de {unidad} por presentación",
            minimo=Decimal("0.000001"),
            permitir_vacio=True,
            valor_actual=cantidad_actual,
        )

        assert costo_compra is not None
        assert cantidad_compra is not None

        insumo.update(
            {
                "nombre": nombre,
                "unidad": unidad,
                "costo_compra": serializar_decimal(costo_compra),
                "cantidad_compra": serializar_decimal(cantidad_compra),
            }
        )

        self.almacen.guardar()
        print("\nInsumo actualizado.")
        print(
            "Nuevo costo unitario: "
            f"{formato_moneda(costo_compra / cantidad_compra)} por {unidad}"
        )
        pausa()

    def reabastecer_insumo(self, grupo: dict[str, Any]) -> None:
        encabezado(f"REABASTECER INSUMO DE {grupo['nombre'].upper()}")
        seleccionado = self.seleccionar_insumo_de_grupo(grupo)
        if seleccionado is None:
            pausa()
            return

        _, insumo = seleccionado
        cantidad = leer_decimal(
            f"Cantidad de {insumo['unidad']} a agregar",
            minimo=Decimal("0.000001"),
        )
        assert cantidad is not None

        existencia_anterior = a_decimal(insumo["existencia"])
        nueva_existencia = existencia_anterior + cantidad
        insumo["existencia"] = serializar_decimal(nueva_existencia)

        if confirmar("¿Deseamos actualizar también el costo de compra?"):
            nuevo_costo = leer_decimal(
                "Nuevo costo total de la presentación",
                minimo=Decimal("0"),
            )
            nueva_cantidad = leer_decimal(
                f"Cantidad de {insumo['unidad']} de esa presentación",
                minimo=Decimal("0.000001"),
            )
            assert nuevo_costo is not None
            assert nueva_cantidad is not None
            insumo["costo_compra"] = serializar_decimal(nuevo_costo)
            insumo["cantidad_compra"] = serializar_decimal(nueva_cantidad)

        self.almacen.guardar()
        print(
            f"\nNueva existencia: {formato_cantidad(nueva_existencia)} "
            f"{insumo['unidad']}."
        )
        pausa()

    def ajustar_existencia(self, grupo: dict[str, Any]) -> None:
        encabezado(f"AJUSTAR EXISTENCIA DE {grupo['nombre'].upper()}")
        seleccionado = self.seleccionar_insumo_de_grupo(grupo)
        if seleccionado is None:
            pausa()
            return

        _, insumo = seleccionado
        actual = a_decimal(insumo["existencia"])
        nueva = leer_decimal(
            f"Existencia real en {insumo['unidad']}",
            minimo=Decimal("0"),
            permitir_vacio=True,
            valor_actual=actual,
        )
        assert nueva is not None

        insumo["existencia"] = serializar_decimal(nueva)
        self.almacen.guardar()
        print("\nExistencia ajustada correctamente.")
        pausa()

    def eliminar_insumo(self, grupo: dict[str, Any]) -> None:
        encabezado(f"ELIMINAR INSUMO DE {grupo['nombre'].upper()}")
        seleccionado = self.seleccionar_insumo_de_grupo(grupo)
        if seleccionado is None:
            pausa()
            return

        insumo_id, insumo = seleccionado
        usos = self.usos_del_insumo(insumo_id)

        if usos:
            print("\nNo podemos eliminar este insumo porque se utiliza en:")
            for uso in usos:
                print(f"- {uso}")
            print("\nPrimero debemos editar o eliminar esas recetas.")
            pausa()
            return

        if confirmar(f"¿Eliminar el insumo '{insumo['nombre']}'?"):
            del grupo["insumos"][insumo_id]
            self.almacen.guardar()
            print("\nInsumo eliminado.")
        else:
            print("\nOperación cancelada.")
        pausa()

    def listar_grupo(self) -> None:
        encabezado("LISTA DE UN GRUPO")
        seleccionado = self.seleccionar_grupo()
        if seleccionado is None:
            pausa()
            return

        _, grupo = seleccionado
        self.imprimir_grupo(grupo)
        pausa()

    def imprimir_grupo(self, grupo: dict[str, Any]) -> None:
        filas = []
        insumos = sorted(
            grupo.get("insumos", {}).values(),
            key=lambda item: item["nombre"].casefold(),
        )

        for insumo in insumos:
            filas.append(
                [
                    insumo["nombre"],
                    formato_moneda(a_decimal(insumo["costo_compra"])),
                    f"{formato_cantidad(a_decimal(insumo['cantidad_compra']))} "
                    f"{insumo['unidad']}",
                    formato_moneda(self.costo_unitario_insumo(insumo)),
                    f"{formato_cantidad(a_decimal(insumo['existencia']))} "
                    f"{insumo['unidad']}",
                ]
            )

        print(f"\nGrupo: {grupo['nombre']}\n")
        imprimir_tabla(
            [
                "Producto / insumo",
                "Costo total",
                "Cantidad por compra",
                "Costo unitario",
                "Unidades restantes",
            ],
            filas,
        )

    def listar_inventario_general(self) -> None:
        encabezado("INVENTARIO GENERAL")
        filas = []

        for registro in self.obtener_insumos():
            insumo = registro["insumo"]
            filas.append(
                [
                    registro["grupo_nombre"],
                    insumo["nombre"],
                    formato_moneda(a_decimal(insumo["costo_compra"])),
                    f"{formato_cantidad(a_decimal(insumo['cantidad_compra']))} "
                    f"{insumo['unidad']}",
                    formato_moneda(self.costo_unitario_insumo(insumo)),
                    f"{formato_cantidad(a_decimal(insumo['existencia']))} "
                    f"{insumo['unidad']}",
                ]
            )

        imprimir_tabla(
            [
                "Grupo",
                "Producto / insumo",
                "Costo total",
                "Cantidad compra",
                "Costo unitario",
                "Unidades restantes",
            ],
            filas,
        )
        pausa()

    # --------------------------- Menú de productos -------------------------

    def menu_productos(self) -> None:
        while True:
            encabezado("MENÚ DE ALIMENTOS Y BEBIDAS")
            print("1. Registrar producto")
            print("2. Editar producto")
            print("3. Eliminar producto")
            print("4. Listar bebidas")
            print("5. Listar alimentos")
            print("6. Listado general")
            print("0. Volver al menú principal")

            opcion = leer_entero("Selecciona una opción", minimo=0, maximo=6)

            if opcion == 0:
                return
            if opcion == 1:
                self.registrar_producto()
            elif opcion == 2:
                self.editar_producto()
            elif opcion == 3:
                self.eliminar_producto()
            elif opcion == 4:
                self.listar_productos("bebida")
            elif opcion == 5:
                self.listar_productos("alimento")
            elif opcion == 6:
                self.listar_productos()

    def registrar_producto(self) -> None:
        encabezado("REGISTRAR PRODUCTO")
        categoria = self.seleccionar_categoria()
        if categoria is None:
            pausa()
            return

        if not self.obtener_insumos():
            print("\nPrimero debemos registrar insumos en el inventario.")
            pausa()
            return

        nombre = leer_texto("Nombre del producto")

        if any(
            producto["nombre"].casefold() == nombre.casefold()
            for producto in self.datos["productos"][categoria].values()
        ):
            print("\nYa existe un producto con ese nombre en la categoría.")
            pausa()
            return

        ingredientes = self.capturar_receta()
        if not ingredientes:
            print("\nEl producto no fue registrado porque no tiene receta.")
            pausa()
            return

        producto_id = nuevo_id()
        producto = {
            "nombre": nombre,
            "ingredientes": ingredientes,
        }
        self.datos["productos"][categoria][producto_id] = producto
        self.almacen.guardar()

        costo = self.costo_producto(producto)
        print("\nProducto registrado correctamente.")
        if costo is not None:
            print(f"Costo de producción por unidad: {formato_moneda(costo)}")
        pausa()

    def capturar_receta(
        self,
        ingredientes_iniciales: Optional[list[dict[str, Any]]] = None,
    ) -> list[dict[str, Any]]:
        ingredientes: dict[str, Decimal] = {}

        if ingredientes_iniciales:
            for ingrediente in ingredientes_iniciales:
                ingredientes[ingrediente["insumo_id"]] = a_decimal(
                    ingrediente["cantidad"]
                )

        while True:
            encabezado("CAPTURA DE RECETA")
            self.imprimir_receta_temporal(ingredientes)

            print("\n1. Agregar o actualizar ingrediente")
            print("2. Quitar ingrediente")
            print("3. Guardar receta")
            print("0. Cancelar")

            opcion = leer_entero("Selecciona una opción", minimo=0, maximo=3)

            if opcion == 0:
                return []
            if opcion == 1:
                seleccionado = self.seleccionar_insumo_general()
                if seleccionado is None:
                    continue

                insumo = seleccionado["insumo"]
                cantidad = leer_decimal(
                    f"Cantidad de {insumo['unidad']} utilizada por producto",
                    minimo=Decimal("0.000001"),
                )
                assert cantidad is not None
                ingredientes[seleccionado["insumo_id"]] = cantidad

            elif opcion == 2:
                if not ingredientes:
                    print("\nLa receta está vacía.")
                    pausa()
                    continue

                detalles = list(ingredientes.items())
                print()
                for indice, (insumo_id, cantidad) in enumerate(detalles, start=1):
                    encontrado = self.buscar_insumo(insumo_id)
                    nombre = encontrado[2]["nombre"] if encontrado else "No disponible"
                    print(f"{indice}. {nombre}: {formato_cantidad(cantidad)}")

                seleccion = leer_entero(
                    "Ingrediente a quitar (0 para cancelar)",
                    minimo=0,
                    maximo=len(detalles),
                )
                if seleccion:
                    del ingredientes[detalles[seleccion - 1][0]]

            elif opcion == 3:
                if not ingredientes:
                    print("\nDebemos agregar al menos un ingrediente.")
                    pausa()
                    continue

                return [
                    {
                        "insumo_id": insumo_id,
                        "cantidad": serializar_decimal(cantidad),
                    }
                    for insumo_id, cantidad in ingredientes.items()
                ]

    def imprimir_receta_temporal(self, ingredientes: dict[str, Decimal]) -> None:
        filas = []
        total = Decimal("0")

        for insumo_id, cantidad in ingredientes.items():
            encontrado = self.buscar_insumo(insumo_id)
            if encontrado is None:
                filas.append(
                    ["Insumo no disponible", formato_cantidad(cantidad), "-", "-"]
                )
                continue

            _, _, insumo = encontrado
            subtotal = cantidad * self.costo_unitario_insumo(insumo)
            total += subtotal
            filas.append(
                [
                    insumo["nombre"],
                    f"{formato_cantidad(cantidad)} {insumo['unidad']}",
                    formato_moneda(self.costo_unitario_insumo(insumo)),
                    formato_moneda(subtotal),
                ]
            )

        print()
        imprimir_tabla(
            ["Insumo", "Cantidad", "Costo unitario", "Subtotal"],
            filas,
        )
        if filas:
            print(f"\nCosto estimado de producción: {formato_moneda(total)}")

    def editar_producto(self) -> None:
        encabezado("EDITAR PRODUCTO")
        categoria = self.seleccionar_categoria()
        if categoria is None:
            pausa()
            return

        seleccionado = self.seleccionar_producto(categoria)
        if seleccionado is None:
            pausa()
            return

        producto_id, producto = seleccionado
        nombre = leer_texto("Nombre", valor_actual=producto["nombre"])

        if any(
            otro_id != producto_id
            and otro["nombre"].casefold() == nombre.casefold()
            for otro_id, otro in self.datos["productos"][categoria].items()
        ):
            print("\nYa existe otro producto con ese nombre.")
            pausa()
            return

        producto["nombre"] = nombre

        if confirmar("¿Deseamos editar la receta?"):
            nueva_receta = self.capturar_receta(producto.get("ingredientes", []))
            if nueva_receta:
                producto["ingredientes"] = nueva_receta
            else:
                print("\nSe conservó la receta anterior.")

        self.almacen.guardar()
        costo = self.costo_producto(producto)
        print("\nProducto actualizado.")
        if costo is not None:
            print(f"Costo de producción: {formato_moneda(costo)}")
        pausa()

    def eliminar_producto(self) -> None:
        encabezado("ELIMINAR PRODUCTO")
        categoria = self.seleccionar_categoria()
        if categoria is None:
            pausa()
            return

        seleccionado = self.seleccionar_producto(categoria)
        if seleccionado is None:
            pausa()
            return

        producto_id, producto = seleccionado
        if confirmar(f"¿Eliminar '{producto['nombre']}' del menú?"):
            del self.datos["productos"][categoria][producto_id]
            self.almacen.guardar()
            print("\nProducto eliminado.")
        else:
            print("\nOperación cancelada.")
        pausa()

    def listar_productos(self, categoria: Optional[str] = None) -> None:
        titulo = (
            CATEGORIAS[categoria].upper()
            if categoria
            else "LISTADO GENERAL DEL MENÚ"
        )
        encabezado(titulo)

        categorias = [categoria] if categoria else ["bebida", "alimento"]
        filas = []

        for categoria_actual in categorias:
            productos = sorted(
                self.datos["productos"][categoria_actual].values(),
                key=lambda item: item["nombre"].casefold(),
            )

            for producto in productos:
                costo = self.costo_producto(producto)
                resumen_ingredientes = []

                for ingrediente in producto.get("ingredientes", []):
                    encontrado = self.buscar_insumo(ingrediente["insumo_id"])
                    if encontrado is None:
                        resumen_ingredientes.append("Insumo no disponible")
                        continue

                    _, _, insumo = encontrado
                    resumen_ingredientes.append(
                        f"{insumo['nombre']}: "
                        f"{formato_cantidad(a_decimal(ingrediente['cantidad']))} "
                        f"{insumo['unidad']}"
                    )

                filas.append(
                    [
                        CATEGORIAS[categoria_actual][:-1],
                        producto["nombre"],
                        formato_moneda(costo) if costo is not None else "No disponible",
                        "; ".join(resumen_ingredientes),
                    ]
                )

        imprimir_tabla(
            ["Tipo", "Producto", "Costo de producción", "Receta por unidad"],
            filas,
        )
        pausa()

    # --------------------------- Ventas ------------------------------------

    def registrar_venta(self) -> None:
        encabezado("REGISTRAR VENTA")
        categoria = self.seleccionar_categoria()
        if categoria is None:
            pausa()
            return

        seleccionado = self.seleccionar_producto(categoria)
        if seleccionado is None:
            pausa()
            return

        producto_id, producto = seleccionado
        cantidad_vendida = leer_entero(
            "Cantidad de unidades vendidas",
            minimo=1,
        )
        assert cantidad_vendida is not None

        if not producto.get("ingredientes"):
            print("\nEl producto no tiene una receta válida.")
            pausa()
            return

        faltantes: list[str] = []
        consumos: list[dict[str, Any]] = []
        costo_unitario_producto = Decimal("0")

        for ingrediente in producto["ingredientes"]:
            encontrado = self.buscar_insumo(ingrediente["insumo_id"])
            if encontrado is None:
                faltantes.append("Un insumo de la receta ya no existe.")
                continue

            _, _, insumo = encontrado
            cantidad_por_producto = a_decimal(ingrediente["cantidad"])
            cantidad_requerida = cantidad_por_producto * cantidad_vendida
            existencia = a_decimal(insumo["existencia"])
            costo_insumo = self.costo_unitario_insumo(insumo)
            costo_unitario_producto += cantidad_por_producto * costo_insumo

            if existencia < cantidad_requerida:
                faltantes.append(
                    f"{insumo['nombre']}: se requieren "
                    f"{formato_cantidad(cantidad_requerida)} {insumo['unidad']} "
                    f"y solo hay {formato_cantidad(existencia)}."
                )

            consumos.append(
                {
                    "insumo_id": ingrediente["insumo_id"],
                    "nombre": insumo["nombre"],
                    "unidad": insumo["unidad"],
                    "cantidad": cantidad_requerida,
                }
            )

        if faltantes:
            print("\nNo podemos registrar la venta por falta de inventario:")
            for faltante in faltantes:
                print(f"- {faltante}")
            pausa()
            return

        costo_total = costo_unitario_producto * cantidad_vendida

        print("\nResumen de la venta")
        print(f"Producto: {producto['nombre']}")
        print(f"Cantidad: {cantidad_vendida}")
        print(
            "Costo de producción unitario: "
            f"{formato_moneda(costo_unitario_producto)}"
        )
        print(f"Costo de producción total: {formato_moneda(costo_total)}")

        if not confirmar("¿Confirmamos la venta y descontamos el inventario?"):
            print("\nVenta cancelada.")
            pausa()
            return

        # El descuento solo ocurre después de validar todos los insumos.
        for consumo in consumos:
            encontrado = self.buscar_insumo(consumo["insumo_id"])
            assert encontrado is not None
            _, _, insumo = encontrado
            nueva_existencia = (
                a_decimal(insumo["existencia"]) - consumo["cantidad"]
            )
            insumo["existencia"] = serializar_decimal(nueva_existencia)

        venta = {
            "id": nuevo_id(),
            "fecha": datetime.now().isoformat(timespec="seconds"),
            "categoria": categoria,
            "producto_id": producto_id,
            "producto": producto["nombre"],
            "cantidad_vendida": cantidad_vendida,
            "costo_unitario_produccion": serializar_decimal(
                costo_unitario_producto
            ),
            "costo_total_produccion": serializar_decimal(costo_total),
            "consumos": [
                {
                    **consumo,
                    "cantidad": serializar_decimal(consumo["cantidad"]),
                }
                for consumo in consumos
            ],
        }
        self.datos["ventas"].append(venta)
        self.almacen.guardar()

        print("\nVenta registrada e inventario actualizado.")
        print("\nExistencias después de la venta:")
        imprimir_tabla(
            ["Insumo", "Consumo", "Existencia restante"],
            [
                [
                    consumo["nombre"],
                    f"{formato_cantidad(consumo['cantidad'])} "
                    f"{consumo['unidad']}",
                    self._existencia_formateada(consumo["insumo_id"]),
                ]
                for consumo in consumos
            ],
        )
        pausa()

    def _existencia_formateada(self, insumo_id: str) -> str:
        encontrado = self.buscar_insumo(insumo_id)
        if encontrado is None:
            return "No disponible"
        _, _, insumo = encontrado
        return (
            f"{formato_cantidad(a_decimal(insumo['existencia']))} "
            f"{insumo['unidad']}"
        )

    def historial_ventas(self) -> None:
        encabezado("HISTORIAL DE VENTAS")
        ventas = list(reversed(self.datos.get("ventas", [])))

        if not ventas:
            print("\nNo hay ventas registradas.")
            pausa()
            return

        limite = leer_entero(
            "Cantidad de ventas a mostrar (Enter = todas)",
            minimo=1,
            permitir_vacio=True,
        )
        if limite is not None:
            ventas = ventas[:limite]

        filas = []
        total_unidades = 0
        total_costo = Decimal("0")

        for venta in ventas:
            fecha = datetime.fromisoformat(venta["fecha"]).strftime(
                "%Y-%m-%d %H:%M"
            )
            cantidad = int(venta["cantidad_vendida"])
            costo = a_decimal(venta["costo_total_produccion"])
            total_unidades += cantidad
            total_costo += costo

            filas.append(
                [
                    fecha,
                    CATEGORIAS.get(venta["categoria"], venta["categoria"]),
                    venta["producto"],
                    cantidad,
                    formato_moneda(
                        a_decimal(venta["costo_unitario_produccion"])
                    ),
                    formato_moneda(costo),
                ]
            )

        imprimir_tabla(
            [
                "Fecha",
                "Categoría",
                "Producto",
                "Unidades",
                "Costo unitario",
                "Costo total",
            ],
            filas,
        )
        print(f"\nUnidades mostradas: {total_unidades}")
        print(f"Costo de producción acumulado: {formato_moneda(total_costo)}")
        pausa()

    # --------------------------- Ejecución ---------------------------------

    def ejecutar(self) -> None:
        while True:
            encabezado("SISTEMA DE CONTROL PARA ALIMENTOS Y BEBIDAS - V2")
            print("1. Inventario")
            print("2. Menú de productos")
            print("3. Registrar venta")
            print("4. Historial de ventas")
            print("0. Salir")

            opcion = leer_entero("Selecciona una opción", minimo=0, maximo=4)

            if opcion == 0:
                self.almacen.guardar()
                print("\nDatos guardados. Hasta luego.\n")
                return
            if opcion == 1:
                self.menu_inventario()
            elif opcion == 2:
                self.menu_productos()
            elif opcion == 3:
                self.registrar_venta()
            elif opcion == 4:
                self.historial_ventas()


def main() -> None:
    try:
        SistemaCafeteria().ejecutar()
    except KeyboardInterrupt:
        print("\n\nPrograma interrumpido. Los cambios ya confirmados quedaron guardados.")
        sys.exit(130)
    except OSError as error:
        print(f"\nError de acceso a archivos: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
