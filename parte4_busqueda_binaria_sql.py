import argparse
import re
import os
import sqlite3
import sys
import unicodedata

def norm(s: str) -> str:
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.casefold()

def siguiente_letra(letra: str) -> str:
    c = letra[0]
    if c == 'z':
        return 'zzzzzzzz'
    return chr(ord(c) + 1)

def lower_bound_por_nombre(arr, clave: str, nombre_key: str) -> int:
    lo, hi = 0, len(arr)
    while lo < hi:
        mid = (lo + hi) // 2
        if norm(arr[mid][nombre_key]) < clave:
            lo = mid + 1
        else:
            hi = mid
    return lo

def detectar_tabla_y_columnas(conn: sqlite3.Connection):
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
    tablas = [r[0] for r in cur.fetchall()]
    if not tablas:
        raise RuntimeError("No se encontraron tablas en la base de datos SQLite cargada.")

    candidatos_nombre = {"nombre", "nombres"}
    candidatos_apellido = {"apellido", "apellidos"}

    for t in tablas:
        info = conn.execute(f"PRAGMA table_info('{t}')").fetchall()
        cols = [r[1] for r in info]
        cols_lower = {c.lower(): c for c in cols}
        nombre_col = next((cols_lower[c] for c in candidatos_nombre if c in cols_lower), None)
        apellido_col = next((cols_lower[c] for c in candidatos_apellido if c in cols_lower), None)
        if nombre_col:
            return t, nombre_col, apellido_col

    return tablas[0], None, None

def cargar_sql_en_memoria(sql_path: str) -> sqlite3.Connection:
    with open(sql_path, "r", encoding="utf-8", errors="ignore") as f:
        sql_script = f.read()

    conn = sqlite3.connect(":memory:")
    sql_script = re.sub(r'(?i)\binsert\s+into\b', 'INSERT OR IGNORE INTO', sql_script)
    conn.executescript(sql_script)
    return conn

def extraer_personas(conn: sqlite3.Connection, tabla: str, nombre_col: str, apellido_col: str):
    select_cols = []
    if nombre_col: select_cols.append(nombre_col)
    if apellido_col: select_cols.append(apellido_col)
    
    try:
        info = conn.execute(f"PRAGMA table_info('{tabla}')").fetchall()
        cols = [r[1] for r in info]
        if "id" in {c.lower() for c in cols}:
            id_col = next(c for c in cols if c.lower() == "id")
            select_cols.insert(0, id_col)
    except Exception:
        pass

    if not select_cols:
        rows = conn.execute(f"SELECT * FROM {tabla}").fetchall()
        colnames = [d[0] for d in conn.execute(f"SELECT * FROM {tabla}").description]
        data = []
        for r in rows:
            obj = {colnames[i]: r[i] for i in range(len(colnames))}
            data.append(obj)
        return data, colnames
    else:
        query = f"SELECT {', '.join(select_cols)} FROM {tabla}"
        cur = conn.execute(query)
        colnames = [d[0] for d in cur.description]
        rows = cur.fetchall()
        data = []
        for r in rows:
            obj = {colnames[i]: r[i] for i in range(len(colnames))}
            data.append(obj)
        return data, colnames

def asegurar_claves(data, colnames):
    lower_map = {c.lower(): c for c in colnames}
    nombre_key = lower_map.get("nombre") or lower_map.get("nombres")
    apellido_key = lower_map.get("apellido") or lower_map.get("apellidos")

    if nombre_key is None and data:
        for k in data[0].keys():
            if isinstance(data[0][k], str):
                nombre_key = k
                break

    return nombre_key, apellido_key

def buscar_nombres_por_letra_binaria(personas_sorted, letra: str, nombre_key: str):
    if not letra or len(letra) != 1:
        raise ValueError("Proporcione una sola letra (p. ej., 'A').")

    a = norm(letra)[0]
    b = siguiente_letra(a)

    left = lower_bound_por_nombre(personas_sorted, a, nombre_key)
    right = lower_bound_por_nombre(personas_sorted, b, nombre_key)

    pref = a
    resultados = [p for p in personas_sorted[left:right] if norm(p[nombre_key]).startswith(pref)]
    return resultados, left, right

def mostrar_menu():
    print("\n" + "="*60)
    print("           BÚSQUEDA BINARIA EN BASE DE DATOS")
    print("="*60)
    print("1. Buscar nombres por letra inicial")
    print("2. Mostrar estadísticas de la base de datos")
    print("3. Ver análisis del Método Maestro")
    print("4. Listar todas las personas (primeras 20)")
    print("5. Salir")
    print("="*60)

def mostrar_estadisticas(data, nombre_key):
    print("\n" + "="*50)
    print("         ESTADÍSTICAS DE LA BASE DE DATOS")
    print("="*50)
    print(f"Total de registros: {len(data)}")
    
    if nombre_key:
        letras_count = {}
        for persona in data:
            nombre = persona.get(nombre_key, "")
            if nombre:
                primera_letra = norm(nombre)[0].upper()
                letras_count[primera_letra] = letras_count.get(primera_letra, 0) + 1
        
        print("\nDistribución por letra inicial:")
        for letra in sorted(letras_count.keys()):
            print(f"  {letra}: {letras_count[letra]} personas")

def mostrar_analisis_maestro():
    print("\n" + "="*60)
    print("     ANÁLISIS DEL MÉTODO MAESTRO - BÚSQUEDA BINARIA")
    print("="*60)
    print("Recurrencia: T(n) = T(n/2) + O(1)")
    print("\nParámetros:")
    print("  • a = 1   → se resuelve 1 subproblema")
    print("  • b = 2   → tamaño del subproblema n/2")
    print("  • f(n) = O(1) → trabajo constante por nivel")
    print("\nCálculo:")
    print("  n^(log_b a) = n^(log_2 1) = n^0 = 1")
    print("  f(n) = Θ(1) → Caso 2 del Método Maestro")
    print("\nConclusión:")
    print("  ✓ Complejidad: Θ(log n)")
    print("  ✓ Costo total con k resultados: O(log n + k)")

def listar_personas(data, nombre_key, apellido_key, limite=20):
    print(f"\n" + "="*50)
    print(f"       PRIMERAS {limite} PERSONAS (ORDENADAS)")
    print("="*50)
    
    for i, persona in enumerate(data[:limite], 1):
        nombre = persona.get(nombre_key, "")
        apellido = persona.get(apellido_key, "") if apellido_key else ""
        sep = " " if apellido else ""
        print(f" {i:>2}. {nombre}{sep}{apellido}")
    
    if len(data) > limite:
        print(f"\n... y {len(data) - limite} personas más.")

def buscar_interactivo(personas_ordenadas, nombre_key, apellido_key):
    while True:
        letra = input("\nIngrese la letra a buscar (o 'q' para volver): ").strip().upper()
        
        if letra.lower() == 'q':
            break
        
        if not letra or len(letra) != 1 or not letra.isalpha():
            print("❌ Por favor ingrese una sola letra válida.")
            continue
        
        try:
            resultados, left, right = buscar_nombres_por_letra_binaria(personas_ordenadas, letra, nombre_key)
            
            print(f"\n" + "="*50)
            print(f"     RESULTADOS PARA LA LETRA '{letra}'")
            print("="*50)
            print(f"Índice inicial: {left}")
            print(f"Índice final: {right}")
            print(f"Total encontrados: {len(resultados)}")
            
            if resultados:
                print(f"\nPrimeros resultados:")
                max_mostrar = min(15, len(resultados))
                for i, p in enumerate(resultados[:max_mostrar], 1):
                    nom = p.get(nombre_key, "")
                    ape = p.get(apellido_key, "") if apellido_key else ""
                    sep = " " if ape else ""
                    print(f" {i:>2}. {nom}{sep}{ape}")
                
                if len(resultados) > max_mostrar:
                    print(f"\n... y {len(resultados) - max_mostrar} más.")
            else:
                print(f"No se encontraron nombres que empiecen con '{letra}'.")
                
        except Exception as e:
            print(f"❌ Error en la búsqueda: {e}")

def menu_principal():
    archivo_sql = None
    
    # Verificar si existe el archivo por defecto
    if os.path.exists("personas_desordenadas.sql"):
        archivo_sql = "personas_desordenadas.sql"
        print(f"✓ Archivo SQL encontrado: {archivo_sql}")
    else:
        archivo_sql = input("Ingrese la ruta del archivo SQL: ").strip()
        if not os.path.exists(archivo_sql):
            print(f"❌ No se encontró el archivo: {archivo_sql}")
            return
    
    try:
        # Cargar datos
        print("Cargando base de datos...")
        conn = cargar_sql_en_memoria(archivo_sql)
        tabla, nombre_col_detectada, apellido_col_detectada = detectar_tabla_y_columnas(conn)
        data, colnames = extraer_personas(conn, tabla, nombre_col_detectada, apellido_col_detectada)
        
        if not data:
            print("❌ No se encontraron registros en la base de datos.")
            return
        
        nombre_key, apellido_key = asegurar_claves(data, [k for k in data[0].keys()])
        
        if not nombre_key:
            print("❌ No se pudo identificar la columna de nombres.")
            return
        
        personas_ordenadas = sorted(data, key=lambda p: norm(p[nombre_key]))
        
        print(f"✓ Base de datos cargada exitosamente")
        print(f"✓ Tabla: {tabla}")
        print(f"✓ Registros: {len(data)}")
        print(f"✓ Columna nombre: {nombre_key}")
        if apellido_key:
            print(f"✓ Columna apellido: {apellido_key}")
        
        # Menú principal
        while True:
            mostrar_menu()
            opcion = input("\nSeleccione una opción (1-5): ").strip()
            
            if opcion == "1":
                buscar_interactivo(personas_ordenadas, nombre_key, apellido_key)
            elif opcion == "2":
                mostrar_estadisticas(data, nombre_key)
            elif opcion == "3":
                mostrar_analisis_maestro()
            elif opcion == "4":
                listar_personas(personas_ordenadas, nombre_key, apellido_key)
            elif opcion == "5":
                print("\n¡Gracias por usar el programa! 👋")
                break
            else:
                print("❌ Opción no válida. Por favor seleccione 1-5.")
                
    except Exception as e:
        print(f"❌ Error: {e}")

def main():
    parser = argparse.ArgumentParser(description="Búsqueda Binaria en Base de Datos SQL")
    parser.add_argument("--sql", help="Ruta al archivo .sql")
    parser.add_argument("--letra", help="Letra a buscar (modo comando)")
    parser.add_argument("--menu", action="store_true", help="Ejecutar en modo menú interactivo")
    args = parser.parse_args()
    
    if not any([args.sql, args.letra, args.menu]):
        menu_principal()
        return
    
    if args.menu:
        menu_principal()
        return
    
    if not args.sql or not args.letra:
        print("❌ Para el modo comando, debe proporcionar --sql y --letra")
        print("💡 Use --menu para el modo interactivo")
        sys.exit(1)
    
    if not os.path.exists(args.sql):
        print(f"❌ No se encontró el archivo SQL: {args.sql}")
        sys.exit(1)

    try:
        conn = cargar_sql_en_memoria(args.sql)
        tabla, nombre_col_detectada, apellido_col_detectada = detectar_tabla_y_columnas(conn)
        data, colnames = extraer_personas(conn, tabla, nombre_col_detectada, apellido_col_detectada)
        
        if not data:
            print("❌ No se encontraron registros en la tabla.")
            sys.exit(1)

        nombre_key, apellido_key = asegurar_claves(data, [k for k in data[0].keys()])

        if not nombre_key:
            print("❌ No se pudo identificar la columna de nombres.")
            sys.exit(1)

        personas_ordenadas = sorted(data, key=lambda p: norm(p[nombre_key]))
        resultados, left, right = buscar_nombres_por_letra_binaria(personas_ordenadas, args.letra, nombre_key)

        print("\n" + "="*50)
        print("        RESULTADOS (BÚSQUEDA BINARIA)")
        print("="*50)
        print(f"Archivo SQL: {os.path.basename(args.sql)}")
        print(f"Tabla: {tabla}")
        print(f"Columna nombre: {nombre_key}")
        if apellido_key:
            print(f"Columna apellido: {apellido_key}")
        print(f"Letra buscada: {args.letra}")
        print(f"Índice inicial: {left}")
        print(f"Índice final: {right}")
        print(f"Total encontrados: {len(resultados)}\n")

        max_mostrar = 50
        for i, p in enumerate(resultados[:max_mostrar], 1):
            nom = p.get(nombre_key, "")
            ape = p.get(apellido_key, "") if apellido_key else ""
            sep = " " if ape else ""
            print(f" {i:>3}. {nom}{sep}{ape}")
        
        if len(resultados) > max_mostrar:
            print(f"... y {len(resultados) - max_mostrar} más.")

        mostrar_analisis_maestro()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
