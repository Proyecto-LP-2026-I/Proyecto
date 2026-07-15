import hashlib
import os
import io
import ast
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file

app = Flask(__name__)
app.secret_key = 'mi_clave_secreta_universitaria'

# Configuración estricta de la estructura horaria académica (Bloques de 45 minutos)
BLOQUES_DEF = [
    "07:00 - 07:45", "07:45 - 08:30", "08:30 - 09:15", "09:15 - 10:00",
    "10:00 - 10:45", "10:45 - 11:30", "11:30 - 12:15", "12:15 - 13:00",
    "13:00 - 13:45", "13:45 - 14:30", "14:30 - 15:15", "15:15 - 16:00",
    "16:00 - 16:45", "16:45 - 17:30"
]

# =====================================================================
# CONFIGURACIÓN DE DIRECCIÓN ABSOLUTA PARA LOS ARCHIVOS .TXT
# =====================================================================
CARPETA_DESTINO = os.path.dirname(os.path.abspath(__file__))

if not os.path.exists(CARPETA_DESTINO):
    os.makedirs(CARPETA_DESTINO)

RUTA_USUARIOS = os.path.join(CARPETA_DESTINO, "usuarios.txt")
RUTA_HORARIOS = os.path.join(CARPETA_DESTINO, "horarios.txt")
RUTA_INSCRIPCIONES = os.path.join(CARPETA_DESTINO, "inscripciones.txt")
RUTA_EVALUACIONES = os.path.join(CARPETA_DESTINO, "evaluaciones.txt")
RUTA_NOTAS = os.path.join(CARPETA_DESTINO, "notas.txt")
RUTA_MENSAJES = os.path.join(CARPETA_DESTINO, "mensajes.txt")
RUTA_PROPUESTAS = os.path.join(CARPETA_DESTINO, "propuestas.txt")
RUTA_CATEDRAS = os.path.join(CARPETA_DESTINO, "catedras.txt")

def inicializar_archivos():
    """Inicializa usuarios base y archivos complementarios."""
    if not os.path.exists(RUTA_USUARIOS):
        with open(RUTA_USUARIOS, "w") as f:
            # usuario|password|rol|email|semestre_actual
            f.write("admin|eb52fc9a4b3a81a2000a9e774d5aa515|coordinador|admin@unefa.edu|0\n") # clave123
            f.write("carlos|70cf5c0095d91b8f2b9798700651df25|profesor|carlos@unefa.edu|0\n")    # profesor123
            f.write("vielmar|5d48dc9e5cbccd186f83fc4c2492ec24|estudiante|vielmar@est.unefa.edu|1\n") # estudiante123
            
    # Asegurar existencia de archivos extendidos
    for ruta in [RUTA_HORARIOS, RUTA_INSCRIPCIONES, RUTA_EVALUACIONES, RUTA_NOTAS, RUTA_MENSAJES, RUTA_PROPUESTAS, RUTA_CATEDRAS]:
        if not os.path.exists(ruta):
            open(ruta, "w").close()

inicializar_archivos()

# =====================================================================
# FUNCIONES AUXILIARES DE PERSISTENCIA Y LÓGICA
# =====================================================================
def comprobar_credenciales(user, password, rol):
    hash_p = hashlib.md5(password.strip().encode()).hexdigest()
    if os.path.exists(RUTA_USUARIOS):
        with open(RUTA_USUARIOS, "r") as f:
            for linea in f:
                p = linea.strip().split("|")
                if len(p) >= 3 and p[0].lower() == user.strip().lower() and p[1] == hash_p and p[2].lower() == rol.strip().lower():
                    return True
    return False

def usuario_ya_existe(nombre):
    if os.path.exists(RUTA_USUARIOS):
        with open(RUTA_USUARIOS, "r") as f:
            return any(linea.strip().split("|")[0].lower() == nombre.strip().lower() for linea in f if linea.strip())
    return False

def profesor_existe_realmente(nombre):
    if os.path.exists(RUTA_USUARIOS):
        with open(RUTA_USUARIOS, "r") as f:
            for linea in f:
                p = linea.strip().split("|")
                if len(p) == 3 and p[0].lower() == nombre.strip().lower() and p[2].lower() == 'profesor':
                    return True
    return False

def construir_matriz_vacia(bloques):
    return {b: {'Lunes': None, 'Martes': None, 'Miércoles': None, 'Jueves': None, 'Viernes': None, 'Sábado': None} for b in bloques}

def obtener_detalles_materia(codigo):
    with open(RUTA_HORARIOS, "r") as f:
        for linea in f:
            p = linea.strip().split("|")
            if len(p) >= 6 and p[0] == codigo:
                # cod|mat|prof|aula|dia|hora|sem
                sem = p[6] if len(p) > 6 else '1'
                return {'codigo': p[0], 'materia': p[1], 'profesor': p[2], 'aula': p[3], 'dia': p[4], 'hora': p[5], 'semestre': sem}
    return None

# =====================================================================
# RUTAS DE CONTROL DE ACCESO
# =====================================================================
@app.route('/')
def inicio(): return redirect(url_for('login'))

@app.route('/logout')
def logout(): session.clear(); return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        usuario = request.form['usuario']
        password = request.form['password']
        rol = request.form['rol']
        if comprobar_credenciales(usuario, password, rol):
            session['usuario'] = usuario.strip().lower()
            session['rol'] = rol.strip().lower()
            return redirect(url_for(f'panel_{session["rol"]}'))
        flash("Credenciales no válidas para el rol seleccionado.", "error")
    return render_template('login.html')

@app.route('/registrar-estudiante', methods=['POST'])
def registrar_estudiante():
    u, p = request.form['nuevo_usuario'].strip().lower(), request.form['nuevo_password'].strip()
    if not u or not p: flash("Campos vacíos.", "error"); return redirect(url_for('login'))
    if usuario_ya_existe(u): flash("El usuario ya existe.", "error"); return redirect(url_for('login'))
    
    email = f"{u}@est.unefa.edu"
    with open(RUTA_USUARIOS, "a") as f: 
        f.write(f"{u}|{hashlib.md5(p.encode()).hexdigest()}|estudiante|{email}|1\n")
    flash("¡Registro estudiantil exitoso!", "success")
    return redirect(url_for('login'))

@app.route('/cambiar-password', methods=['POST'])
def cambiar_password():
    if 'usuario' not in session: return redirect(url_for('login'))
    u = session['usuario']
    p_nueva = request.form['nueva_clave'].strip()

    if not p_nueva: flash("Clave vacía.", "error"); return redirect(url_for(f'panel_{session["rol"]}'))

    lineas = []
    if os.path.exists(RUTA_USUARIOS):
        with open(RUTA_USUARIOS, "r") as f: lineas = f.readlines()

    with open(RUTA_USUARIOS, "w") as f:
        for l in lineas:
            parts = l.strip().split("|")
            if parts[0].lower() == u.lower():
                parts[1] = hashlib.md5(p_nueva.encode()).hexdigest()
                f.write("|".join(parts) + "\n")
            else:
                f.write(l)

    flash("Contraseña actualizada con éxito.", "success")
    return redirect(url_for(f'panel_{session["rol"]}'))

@app.route('/recuperar-password', methods=['POST'])
def recuperar_password():
    u = request.form['usuario'].strip().lower()
    email = request.form['email'].strip().lower()

    lineas = []
    encontrado = False
    nueva_temp = "TEMPORAL123"
    hash_temp = hashlib.md5(nueva_temp.encode()).hexdigest()

    if os.path.exists(RUTA_USUARIOS):
        with open(RUTA_USUARIOS, "r") as fr: 
            lineas = fr.readlines()

    for i, line in enumerate(lineas):
        p = line.strip().split("|")
        if len(p) >= 5 and p[0].lower() == u and p[3].lower() == email:
            p[1] = hash_temp
            lineas[i] = "|".join(p) + "\n"
            encontrado = True
            break
            
    if encontrado:
        with open(RUTA_USUARIOS, "w") as fw:
            fw.writelines(lineas)
        flash(f"Se ha enviado una clave temporal a su correo (Simulado). Use: {nueva_temp}", "success")
        return redirect(url_for('login'))

    flash("Datos de recuperación no coinciden.", "error")
    return redirect(url_for('login'))

# =====================================================================
# INTERFAZ DEL ESTUDIANTE (CON REQUERIMIENTOS SOLICITADOS)
# =====================================================================
@app.route('/estudiante')
def panel_estudiante():
    if 'rol' not in session or session['rol'] != 'estudiante': return redirect(url_for('login'))
    estudiante = session['usuario']
    
    inscritas = []
    with open(RUTA_INSCRIPCIONES, "r") as f:
        inscritas = [linea.strip().split("|")[1] for linea in f if linea.strip() and linea.strip().split("|")[0].lower() == estudiante.lower()]

    matriz = construir_matriz_vacia(BLOQUES_DEF)
    oferta_total = []
    with open(RUTA_HORARIOS, "r") as f:
        for linea in f:
            if not linea.strip(): continue
            p = linea.strip().split("|")
            cod, mat, prof, aula, dia, hora = p[:6]
            info = {'codigo': cod, 'materia': mat, 'profesor': prof, 'aula': aula, 'dia': dia, 'hora': hora}
            oferta_total.append(info)
            if cod in inscritas and hora in matriz and dia in matriz[hora]:
                matriz[hora][dia] = info

    evaluaciones = []
    with open(RUTA_EVALUACIONES, "r") as f:
        for linea in f:
            if not linea.strip(): continue
            cod, tipo, desc, fecha = linea.strip().split("|")
            if cod in inscritas:
                evaluaciones.append({'codigo': cod, 'tipo': tipo, 'descripcion': desc, 'fecha': fecha})

    total_materias_evaluadas = 0
    materias_aprobadas_count = 0
    detalles_calificaciones = []
    aprobadas_historial = []
    
    if os.path.exists(RUTA_NOTAS):
        with open(RUTA_NOTAS, "r") as f:
            for linea in f:
                if not linea.strip(): continue
                est, cod, c1, c2, c3, c4 = linea.strip().split("|")
                if est.lower() == estudiante.lower():
                    total_materias_evaluadas += 1
                    nota_final = (float(c1) + float(c2) + float(c3) + float(c4)) / 4
                    mat_det = obtener_detalles_materia(cod)
                    nombre_materia = mat_det['materia'] if mat_det else ''
                    sem = mat_det['semestre'] if mat_det else '?'

                    info_nota = {
                        'codigo': cod, 'materia': nombre_materia, 'semestre': sem,
                        'c1': c1, 'c2': c2, 'c3': c3, 'c4': c4, 'final': round(nota_final, 2)
                    }

                    if nota_final >= 10:
                        materias_aprobadas_count += 1
                        aprobadas_historial.append(info_nota)

                    detalles_calificaciones.append(info_nota)
    
    contador_notas = f"{materias_aprobadas_count}/{len(inscritas) if inscritas else 0}"
    materias_disponibles = [m for m in oferta_total if m['codigo'] not in inscritas]
    contador_matricula = len(materias_disponibles)

    mensajes = []
    msg_pendientes = 0
    if os.path.exists(RUTA_MENSAJES):
        with open(RUTA_MENSAJES, "r") as f:
            for idx, linea in enumerate(f):
                if not linea.strip(): continue
                rem, dest, msg, fec, leido = linea.strip().split("|")
                if dest == estudiante:
                    mensajes.append({'idx': idx, 'remitente': rem, 'mensaje': msg, 'fecha': fec, 'leido': leido})
                    if leido == 'No':
                        msg_pendientes += 1

    profesores_destino = []
    with open(RUTA_USUARIOS, "r") as f:
        for linea in f:
            p = linea.strip().split("|")
            if len(p) >= 3 and p[2] == 'profesor': profesores_destino.append(p[0])

    return render_template('estudiante.html', 
                           bloques_horas=BLOQUES_DEF, 
                           matriz_horaria=matriz, 
                           oferta=materias_disponibles, 
                           inscritas=inscritas,
                           evaluaciones=evaluaciones,
                           contador_notas=contador_notas,
                           contador_matricula=contador_matricula,
                           msg_pendientes=msg_pendientes,
                           mensajes_buzon=mensajes,
                           profesores=profesores_destino,
                           calificaciones=detalles_calificaciones,
                           aprobadas_historial=aprobadas_historial)

# =====================================================================
# ACCIONES DE INSCRIPCIÓN, MENSAJERÍA Y ELIMINACIÓN
# =====================================================================
@app.route('/inscribir-materia', methods=['POST'])
def inscribir_materia():
    if 'rol' not in session or session['rol'] != 'estudiante': return redirect(url_for('login'))
    estudiante = session['usuario']
    codigo = request.form['codigo_materia'].strip()
    nueva = obtener_detalles_materia(codigo)
    
    if not nueva:
        flash("La materia seleccionada no es válida o no existe.", "error")
        return redirect(url_for('panel_estudiante'))

    user_sem = "1"
    if os.path.exists(RUTA_USUARIOS):
        with open(RUTA_USUARIOS, "r") as f:
            for line in f:
                p = line.strip().split("|")
                if p[0].lower() == estudiante.lower() and len(p) >= 5:
                    user_sem = p[4]
                    break

    if nueva['semestre'] != user_sem:
        flash(f"Esta materia es del semestre {nueva['semestre']}. Tu semestre actual es {user_sem}.", "error")
        return redirect(url_for('panel_estudiante'))

    with open(RUTA_INSCRIPCIONES, "r") as f:
        for linea in f:
            if not linea.strip(): continue
            est, cod = linea.strip().split("|")
            if est.lower() == estudiante.lower():
                if cod == codigo: flash("Ya inscrita.", "error"); return redirect(url_for('panel_estudiante'))
                act = obtener_detalles_materia(cod)
                if act and act['dia'] == nueva['dia'] and act['hora'] == nueva['hora']:
                    flash(f"Choque con {act['materia']}.", "error"); return redirect(url_for('panel_estudiante'))

    with open(RUTA_INSCRIPCIONES, "a") as f: f.write(f"{estudiante}|{codigo}\n")
    with open(RUTA_NOTAS, "a") as f: f.write(f"{estudiante}|{codigo}|0|0|0|0\n")
    
    flash("Materia inscrita exitosamente.", "success")
    return redirect(url_for('panel_estudiante'))

@app.route('/eliminar-materia', methods=['POST'])
def eliminar_materia():
    if 'rol' not in session or session['rol'] != 'estudiante': return redirect(url_for('login'))
    estudiante = session['usuario']
    codigo = request.form['codigo_materia'].strip()
    
    lineas = []
    with open(RUTA_INSCRIPCIONES, "r") as f: lineas = f.readlines()
    with open(RUTA_INSCRIPCIONES, "w") as f:
        for l in lineas:
            if l.strip() and not (l.strip().split("|")[0].lower() == estudiante.lower() and l.strip().split("|")[1] == codigo):
                f.write(l)
                
    lineas_n = []
    with open(RUTA_NOTAS, "r") as f: lineas_n = f.readlines()
    with open(RUTA_NOTAS, "w") as f:
        for l in lineas_n:
            if l.strip() and not (l.strip().split("|")[0].lower() == estudiante.lower() and l.strip().split("|")[1] == codigo):
                f.write(l)

    flash("Materia dada de baja de tu carga académica.", "success")
    return redirect(url_for('panel_estudiante'))

@app.route('/enviar-mensaje', methods=['POST'])
def enviar_mensaje():
    if 'usuario' not in session: return redirect(url_for('login'))
    
    remitente = session['usuario']
    destinatario = request.form['destinatario']
    contenido = request.form['mensaje'].strip()
    fecha_envio = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    if contenido:
        with open(RUTA_MENSAJES, "a") as f:
            f.write(f"{remitente}|{destinatario}|{contenido}|{fecha_envio}|No\n")
        flash("Mensaje académico enviado de forma segura.", "success")
    return redirect(url_for(f'panel_{session["rol"]}'))

@app.route('/borrar-mensaje/<int:idx>')
def borrar_mensaje(idx):
    if 'rol' not in session: return redirect(url_for('login'))

    lineas = []
    if os.path.exists(RUTA_MENSAJES):
        with open(RUTA_MENSAJES, "r") as f:
            lineas = f.readlines()

    if 0 <= idx < len(lineas):
        del lineas[idx]
        with open(RUTA_MENSAJES, "w") as f:
            f.writelines(lineas)
        flash("Mensaje eliminado correctamente.", "success")

    return redirect(url_for(f'panel_{session["rol"]}'))

# =====================================================================
# MODULO COORDINADOR
# =====================================================================
@app.route('/coordinador')
def panel_coordinador():
    if 'rol' not in session or session['rol'] != 'coordinador': return redirect(url_for('login'))

    solicitudes = []
    if os.path.exists(RUTA_PROPUESTAS):
        with open(RUTA_PROPUESTAS, "r") as f:
            for linea in f:
                if not linea.strip(): continue
                p = linea.strip().split("|")
                if len(p) == 5:
                    solicitudes.append({'profesor': p[0], 'materia': p[1], 'dia': p[2], 'bloque': p[3], 'justificacion': p[4]})

    profesores = []
    estudiantes = []
    if os.path.exists(RUTA_USUARIOS):
        with open(RUTA_USUARIOS, "r") as f:
            for linea in f:
                p = linea.strip().split("|")
                if len(p) >= 3:
                    if p[2] == 'profesor':
                        cats = []
                        if os.path.exists(RUTA_CATEDRAS):
                            with open(RUTA_CATEDRAS, "r") as fc:
                                cats = [lc.strip().split("|")[1] for lc in fc if lc.strip() and lc.strip().split("|")[0] == p[0]]
                        profesores.append({'nombre': p[0], 'catedras': cats})
                    elif p[2] == 'estudiante': estudiantes.append(p[0])

    mensajes = []
    if os.path.exists(RUTA_MENSAJES):
        with open(RUTA_MENSAJES, "r") as f:
            for idx, linea in enumerate(f):
                if not linea.strip(): continue
                rem, dest, msg, fec, leido = linea.strip().split("|")
                if dest == 'coordinador':
                    mensajes.append({'idx': idx, 'remitente': rem, 'mensaje': msg, 'fecha': fec})

    return render_template('coordinador.html',
                           bloques_horas=BLOQUES_DEF,
                           solicitudes_horario=solicitudes,
                           profesores_lista=profesores,
                           estudiantes_lista=estudiantes,
                           mensajes_buzon=mensajes)

@app.route('/crear-cuenta-profesor', methods=['POST'])
def crear_cuenta_profesor():
    if 'rol' not in session or session['rol'] != 'coordinador': return redirect(url_for('login'))
    u = request.form['nuevo_usuario'].strip().lower()
    p = request.form['nueva_clave'].strip()
    mat_nom = request.form['materia_nombre'].strip()
    
    if usuario_ya_existe(u):
        flash("El usuario docente ya existe.", "error")
        return redirect(url_for('panel_coordinador'))

    email = f"{u}@unefa.edu"
    with open(RUTA_USUARIOS, "a") as f:
        f.write(f"{u}|{hashlib.md5(p.encode()).hexdigest()}|profesor|{email}|0\n")

    with open(RUTA_CATEDRAS, "a") as f:
        f.write(f"{u}|{mat_nom}\n")

    flash(f"Cuenta para Prof. {u} creada. Cátedra: {mat_nom}", "success")
    return redirect(url_for('panel_coordinador'))

@app.route('/eliminar-usuario/<username>')
def eliminar_usuario(username):
    if 'rol' not in session or session['rol'] != 'coordinador': return redirect(url_for('login'))

    lineas = []
    if os.path.exists(RUTA_USUARIOS):
        with open(RUTA_USUARIOS, "r") as f: lineas = f.readlines()
    with open(RUTA_USUARIOS, "w") as f:
        for l in lineas:
            if l.strip() and l.strip().split("|")[0].lower() != username.lower():
                f.write(l)

    lineas_c = []
    if os.path.exists(RUTA_CATEDRAS):
        with open(RUTA_CATEDRAS, "r") as f: lineas_c = f.readlines()
    with open(RUTA_CATEDRAS, "w") as f:
        for l in lineas_c:
            if l.strip() and l.strip().split("|")[0].lower() != username.lower():
                f.write(l)

    flash(f"Usuario {username} eliminado del sistema.", "success")
    return redirect(url_for('panel_coordinador'))

@app.route('/agregar-catedra', methods=['POST'])
def agregar_catedra():
    if 'rol' not in session or session['rol'] != 'coordinador': return redirect(url_for('login'))
    profesor = request.form['profesor']
    materia = request.form['materia'].strip()

    if materia:
        ya_existe = False
        if os.path.exists(RUTA_CATEDRAS):
            with open(RUTA_CATEDRAS, "r") as f:
                for line in f:
                    if line.strip() == f"{profesor}|{materia}":
                        ya_existe = True; break

        if not ya_existe:
            with open(RUTA_CATEDRAS, "a") as f:
                f.write(f"{profesor}|{materia}\n")
            flash(f"Cátedra '{materia}' asignada a {profesor}.", "success")
        else:
            flash("Esa cátedra ya está asignada al docente.", "error")

    return redirect(url_for('panel_coordinador'))

@app.route('/enviar-mensaje-coordinador', methods=['POST'])
def enviar_mensaje_coordinador():
    if 'rol' not in session or session['rol'] != 'coordinador': return redirect(url_for('login'))
    remitente = 'coordinador'
    dest_raw = request.form['destinatario'].strip()
    
    # Manejo de error de FrontEnd (Diccionario enviado como String en vez del nombre)
    try:
        if dest_raw.startswith('{'):
            dest_dict = ast.literal_eval(dest_raw)
            destinatario = dest_dict.get('nombre', dest_raw)
        else:
            destinatario = dest_raw
    except:
        destinatario = dest_raw

    contenido = request.form['mensaje'].strip()
    fecha_envio = datetime.now().strftime("%Y-%m-%d %H:%M")

    if contenido:
        with open(RUTA_MENSAJES, "a") as f:
            f.write(f"{remitente}|{destinatario}|{contenido}|{fecha_envio}|No\n")
        flash("Directriz enviada correctamente.", "success")
    return redirect(url_for('panel_coordinador'))

@app.route('/aprobar-propuesta/<int:idx>')
def aprobar_propuesta(idx):
    if 'rol' not in session or session['rol'] != 'coordinador': return redirect(url_for('login'))

    lineas = []
    with open(RUTA_PROPUESTAS, "r") as f:
        lineas = f.readlines()

    if 0 <= idx < len(lineas):
        prop = lineas[idx].strip().split("|")
        prof, mat, dia, bloque, just = prop
        cod = f"MAT-{hashlib.md5(mat.encode()).hexdigest()[:3].upper()}"

        with open(RUTA_HORARIOS, "a") as f:
            f.write(f"{cod}|{mat}|{prof}|{just}|{dia}|{bloque}\n")

        del lineas[idx]
        with open(RUTA_PROPUESTAS, "w") as f:
            f.writelines(lineas)

        flash("Propuesta aprobada y cargada al sistema.", "success")
    return redirect(url_for('panel_coordinador'))

@app.route('/rechazar-propuesta/<int:idx>')
def rechazar_propuesta(idx):
    if 'rol' not in session or session['rol'] != 'coordinador': return redirect(url_for('login'))

    lineas = []
    with open(RUTA_PROPUESTAS, "r") as f:
        lineas = f.readlines()

    if 0 <= idx < len(lineas):
        del lineas[idx]
        with open(RUTA_PROPUESTAS, "w") as f:
            f.writelines(lineas)
        flash("Propuesta rechazada y eliminada.", "success")
    return redirect(url_for('panel_coordinador'))

@app.route('/guardar-horario', methods=['POST'])
def guardar_horario():
    if 'rol' not in session or session['rol'] != 'coordinador': return redirect(url_for('login'))
    
    cod, mat, prof, aula, dia, hora = request.form['codigo'], request.form['materia'], request.form['profesor'].strip().lower(), request.form['aula'], request.form['dia'], request.form['hora']
    if not profesor_existe_realmente(prof): flash("Profesor inexistente.", "error"); return redirect(url_for('panel_coordinador'))
    
    with open(RUTA_HORARIOS, "r") as f:
        for linea in f:
            if not linea.strip(): continue
            parts = linea.strip().split("|")
            if len(parts) == 6:
                _, _, c_prof, c_aula, c_dia, c_hora = parts
                if c_dia == dia and c_hora == hora:
                    if c_aula == aula: flash("Aula ocupada.", "error"); return redirect(url_for('panel_coordinador'))
                    if c_prof == prof: flash("Profesor con choque horario.", "error"); return redirect(url_for('panel_coordinador'))

    with open(RUTA_HORARIOS, "a") as f: f.write(f"{cod}|{mat}|{prof}|{aula}|{dia}|{hora}\n")
    flash("Clase guardada globalmente.", "success")
    return redirect(url_for('panel_coordinador'))

# =====================================================================
# MODULO PROFESOR (GESTIÓN DE EVALUACIONES Y CALIFICACIONES DE CORTES)
# =====================================================================
@app.route('/profesor')
def panel_profesor():
    if 'rol' not in session or session['rol'] != 'profesor': return redirect(url_for('login'))
    profesor = session['usuario']
    
    mis_materias = []
    matriz = construir_matriz_vacia(BLOQUES_DEF)
    with open(RUTA_HORARIOS, "r") as f:
        for linea in f:
            if not linea.strip(): continue
            p = linea.strip().split("|")
            cod, mat, prf, aula, dia, hora = p[:6]
            if prf == profesor:
                mis_materias.append({'codigo': cod, 'materia': mat})
                if hora in matriz and dia in matriz[hora]:
                    matriz[hora][dia] = {'codigo': cod, 'materia': mat, 'aula': aula}

    alumnos_carga = []
    with open(RUTA_INSCRIPCIONES, "r") as f:
        for linea in f:
            if not linea.strip(): continue
            est, cod = linea.strip().split("|")
            est = est.lower()
            if any(m['codigo'] == cod for m in mis_materias):
                alumnos_carga.append({'estudiante': est, 'codigo_materia': cod})

    estudiantes_unicos = sorted(list(set(a['estudiante'] for a in alumnos_carga)))

    mensajes = []
    if os.path.exists(RUTA_MENSAJES):
        with open(RUTA_MENSAJES, "r") as f:
            for idx, linea in enumerate(f):
                if not linea.strip(): continue
                rem, dest, msg, fec, leido = linea.strip().split("|")
                if dest == profesor:
                    mensajes.append({'idx': idx, 'remitente': rem, 'mensaje': msg, 'fecha': fec})

    mis_catedras = []
    if os.path.exists(RUTA_CATEDRAS):
        with open(RUTA_CATEDRAS, "r") as f:
            mis_catedras = [l.strip().split("|")[1] for l in f if l.strip() and l.strip().split("|")[0].lower() == profesor.lower()]

    evals = []
    hoy = datetime.now()
    if os.path.exists(RUTA_EVALUACIONES):
        with open(RUTA_EVALUACIONES, "r") as f:
            for linea in f:
                if not linea.strip(): continue
                cod, tipo, desc, fecha = linea.strip().split("|")
                try:
                    fecha_obj = datetime.strptime(fecha, "%Y-%m-%d")
                    diferencia = hoy - fecha_obj
                    if diferencia.days > 1: continue
                except: pass

                if any(m['codigo'] == cod for m in mis_materias):
                    evals.append({'codigo': cod, 'tipo': tipo, 'descripcion': desc, 'fecha': fecha})

    return render_template('profesor.html',
                           bloques_horas=BLOQUES_DEF,
                           matriz_horaria=matriz,
                           materias=mis_materias,
                           mis_catedras=mis_catedras,
                           alumnos=alumnos_carga,
                           estudiantes_unicos=estudiantes_unicos,
                           mensajes_buzon=mensajes,
                           evaluaciones=evals)

@app.route('/crear-evaluacion', methods=['POST'])
def crear_evaluacion():
    if 'rol' not in session or session['rol'] != 'profesor': return redirect(url_for('login'))
    cod, tipo, desc, fecha = request.form['codigo_materia'], request.form['tipo'], request.form['descripcion'], request.form['fecha']
    with open(RUTA_EVALUACIONES, "a") as f: f.write(f"{cod}|{tipo}|{desc}|{fecha}\n")
    flash("Evaluación publicada correctamente.", "success")
    return redirect(url_for('panel_profesor'))

@app.route('/asignar-nota', methods=['POST'])
def asignar_nota():
    if 'rol' not in session or session['rol'] != 'profesor': return redirect(url_for('login'))
    
    inscripcion = request.form['inscripcion'].split('|')
    if len(inscripcion) != 2:
        flash("Error en los datos de inscripción.", "error")
        return redirect(url_for('panel_profesor'))

    est, cod = inscripcion[0].strip().lower(), inscripcion[1].strip()
    c1, c2, c3, c4 = request.form['c1'], request.form['c2'], request.form['c3'], request.form['c4']
    
    lineas = []
    encontrado = False
    if os.path.exists(RUTA_NOTAS):
        with open(RUTA_NOTAS, "r") as f:
            lineas = f.readlines()

    with open(RUTA_NOTAS, "w") as f:
        for l in lineas:
            if l.strip() and l.strip().split("|")[0].lower() == est and l.strip().split("|")[1] == cod:
                f.write(f"{est}|{cod}|{c1}|{c2}|{c3}|{c4}\n")
                encontrado = True
            else:
                f.write(l)
        if not encontrado:
            f.write(f"{est}|{cod}|{c1}|{c2}|{c3}|{c4}\n")

    flash("Calificaciones de los 4 cortes actualizadas.", "success")
    return redirect(url_for('panel_profesor'))

@app.route('/enviar-propuesta-horario', methods=['POST'])
def enviar_propuesta_horario():
    if 'rol' not in session or session['rol'] != 'profesor': return redirect(url_for('login'))

    profesor = session['usuario']
    materia = request.form['materia_propuesta']
    dia = request.form['dia_propuesta']
    bloque = request.form['bloque_propuesta']
    justificacion = request.form['justificacion_propuesta'].strip()

    if materia and dia and bloque and justificacion:
        with open(RUTA_PROPUESTAS, "a") as f:
            f.write(f"{profesor}|{materia}|{dia}|{bloque}|{justificacion}\n")
        flash("Tu propuesta de horario ha sido enviada a coordinación.", "success")
    else:
        flash("Todos los campos de la propuesta son obligatorios.", "error")

    return redirect(url_for('panel_profesor'))

# =====================================================================
# REPORTE DE HORARIO EN PDF (NATIVO EN MEMORIA)
# =====================================================================
@app.route('/descargar-horario')
def descargar_horario():
    if 'rol' not in session or session['rol'] not in ['estudiante', 'profesor']: return redirect(url_for('login'))
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors

    usuario = session['usuario']
    rol = session['rol']
    usuario_nombre = usuario.upper()
    matriz = construir_matriz_vacia(BLOQUES_DEF)
    
    inscritas = []
    if rol == 'estudiante':
        with open(RUTA_INSCRIPCIONES, "r") as f:
            inscritas = [linea.strip().split("|")[1] for linea in f if linea.strip() and linea.strip().split("|")[0].lower() == usuario.lower()]

    with open(RUTA_HORARIOS, "r") as f:
        for linea in f:
            if not linea.strip(): continue
            parts = linea.strip().split("|")
            codigo, materia, profesor, aula, dia, hora = parts[:6]

            if rol == 'estudiante' and codigo in inscritas and hora in matriz and dia in matriz[hora]:
                matriz[hora][dia] = {'codigo': codigo, 'materia': materia, 'profesor': profesor, 'aula': aula}
            elif rol == 'profesor' and profesor.lower() == usuario.lower() and hora in matriz and dia in matriz[hora]:
                matriz[hora][dia] = {'codigo': codigo, 'materia': materia, 'profesor': profesor, 'aula': aula}

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), rightMargin=20, leftMargin=20, topMargin=20, bottomMargin=20)
    story, styles = [], getSampleStyleSheet()
    
    title_style = ParagraphStyle('T1', parent=styles['Heading1'], fontSize=18, textColor=colors.HexColor('#1a365d'), spaceAfter=10)
    text_style = ParagraphStyle('T2', parent=styles['Normal'], fontSize=8, leading=10)
    header_style = ParagraphStyle('T3', parent=styles['Normal'], fontSize=9, textColor=colors.white, alignment=1)

    story.append(Paragraph(f"UNIVERSIDAD NACIONAL - COMPROBANTE DE INSCRIPCIÓN HORARIA ({usuario_nombre})", title_style))
    story.append(Spacer(1, 10))
    
    dias = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']
    tabla_datos = [[Paragraph(f"<b>{d}</b>", header_style) for d in ['Bloque'] + dias]]
    
    for bloque in BLOQUES_DEF:
        fila = [Paragraph(f"<b>{bloque}</b>", text_style)]
        for dia in dias:
            clase = matriz[bloque][dia]
            fila.append(Paragraph(f"<b>{clase['materia']}</b><br/>{clase['aula']}" if clase else "", text_style))
        tabla_datos.append(fila)
        
    t = Table(tabla_datos, colWidths=[80] + [110]*6)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1a365d')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8fafc')])
    ]))
    story.append(t)
    doc.build(story)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name=f"Horario_{usuario_nombre}.pdf", mimetype='application/pdf')

if __name__ == '__main__':
    app.run(debug=True)