import cv2
import numpy as np
import pygame
import threading
import time
from datetime import datetime

fire_reported = 0
alarm_status = False

start_time = None
fire_start_time = None

#evitar falsos positivos
last_areas = []         #guardar areas anteriores para medir cambios
persistencia_seg = 1  #segundos que debe persistir el fuego para activar alarma
last_fire_time = None #ultima vez que se detecto fuego


#Configuracion de alarma con pygame
def play_audio():
    pygame.mixer.init()
    pygame.mixer.music.load("music.mp3")
    pygame.mixer.music.play(-1)

def stop_audio():
    pygame.mixer.music.stop()


#Activando camara con cv2
video = cv2.VideoCapture(0)                             #Funcion para abrir la camara, detectar el video de la camara
last_gray = None                                        #Variable para almacenar el ultimo frame en escala de grises                       


#Blucle para analizar cada frame
while True:
    ret, frame = video.read()                           #frame = es la imagen o los frames que se lee de la camara
    if not ret:                                         #ret indica si el frame se leyo correctamente, sino sale del blucle, quisas la camara no esta conectada
        break

    frame = cv2.resize(frame,(800,600)) #dsize         #Redimensionar la imagen o frame a 640x480 Ancho x Altura y resize fija la resolucion en base a estos datos
    #ajustamos el brillo y el contraste
    brightness = 10
    contrast = 1.5
    frame = cv2.convertScaleAbs(frame, alpha=contrast, beta=brightness) #Ajustar brillo y contraste de la imagen

    #-----> Deteccion de movimiento
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (21,21),0)

    if last_gray is not None:
        diff = cv2.absdiff(last_gray, gray)               #Diferencia absoluta entre el frame actual y el anterior
        _, thresh = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)    #Umbralizar la diferencia para obtener una imagen binaria
        movimiento = np.sum(thresh) > 50000               #Si la suma de los pixeles blancos es mayor a 50000 hay movimiento
    else:
        movimiento = False
    last_gray = gray

    #-----> Deteccion de color fuego
    blur = cv2.GaussianBlur(frame, (15, 15), 0)         #reduce ruido y pequeñas variaciones de color
    hsv = cv2.cvtColor(blur, cv2.COLOR_BGR2HSV)         #Convertir de BGR a HSV, es mas robusto para detectar colores 

    lower = [5,150,200]
    upper = [25,255,255]

    lower = np.array(lower, dtype="uint8")
    upper = np.array(upper, dtype="uint8")
    mask = cv2.inRange(hsv, lower, upper)               #Crear una mascara para detectar el color (lo q dice esto si es fuego y esto no)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)       #Encontrar los contornos de la mascara

    fire_detected = False
    riesgo = None

    for contour in contours:
        area = cv2.contourArea(contour)                 #Area en píxeles del contorno.
        if area > 500:                           #Si el area es mayor a 500 pixeles es posible que sea fuego 

            # Filtrar áreas que no cambian mucho (falsos positivos)
            last_areas.append(area)                 #Agregar el area actual a la lista de areas
            if len(last_areas) > 5:                 #Mantener solo las ultimas 5 areas
                last_areas.pop(0)

            variation = abs(last_areas[-1] - last_areas[-2]) if len(last_areas) >= 2 else 0  #Calcular la variacion entre el area actual y la anterior


            #Condicion: color , movimiento y variacion de areas

            if movimiento and variation > 500:

                fire_detected=True
                last_fire_time = time.time()          #Actualizar la ultima vez que se detecto fuego
                x, y, w, h = cv2.boundingRect(contour)
                
                # clasificacion de riesgo segun tamaño
                if area < 6000:
                    riesgo = "Riesgo menor"
                    color = (0, 255, 255) #0,255,0 , verde                       #amarillo
                
                else:
                    riesgo = "Riesgo mayor"
                    color = (0, 0, 255) #0,0,255 , rojo                           #rojo

                #Dibujar rectangulo y texto en la imagen (como ya se detecto movimiento y variacion)
                cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)                                                                 #usamos el color del riesgo  #Dibujar en la imagen
                cv2.putText(frame, f"fuego detectado: {riesgo}", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2, cv2.LINE_AA)    # usamos color y riesgo      #Dibujar en la imagen

                #contador de fuego con movimiento
                if start_time is None:
                    start_time = time.time()
                    fire_start_time = datetime.now()
                    print(f"fuego detectado a las: {fire_start_time.strftime('%H:%M:%S')}")
                
                elapsed = int(time.time() - start_time)
                cv2.putText(frame, f"Tiempo de fuego: {elapsed}s", (x,y+h+30), cv2.FONT_HERSHEY_SIMPLEX, 0.8,color, 2, cv2.LINE_AA)  #Dibujar en la imagen

    #------> Persistencia de deteccion
    if last_fire_time and (time.time() - last_fire_time < persistencia_seg):
        fire_detected = True
        #Baner de alerta en lo superior de la pantalla
        cv2.putText(frame, ">:v ALERTA DE FUEGOOOOO >:v", (75,60), cv2.FONT_HERSHEY_DUPLEX, 1.3, (0,0,255), 3, cv2.LINE_AA)
    else:
        fire_detected = False
        start_time = None
        fire_start_time = None

    cv2.imshow("Resultado", frame)                      #mostrar ventana y leer teclas el cuadrito del aviso y todo


    #-----> Manejo de alarma con persistencia
    if fire_detected and movimiento:                 #Si se detecta fuego y movimiento suma 1 al reporte o contador 
        fire_reported += 1
    else:
        fire_reported = 0

    #if fire_reported >= 2 and not alarm_status : 
    if fire_reported  and not alarm_status :        #Si el contador es mayor o igual a 1 activa la alarma (cambiar a mayor a uno)
        threading.Thread(target=play_audio).start() #Iniciar hilo para reproducir audio
        print("Alarma de fuego activada")
        alarm_status = True

    #if fire_reported == 0 and alarm_status:
    if not fire_reported and alarm_status:
        stop_audio()
        print("Alarma de fuego desactivada")
        alarm_status = False

    key = cv2.waitKey(1)                                    # devuelve -1 si no hay tecla; 27 = ESC.  
    if key == 27 or cv2.getWindowProperty("Resultado", cv2.WND_PROP_VISIBLE) < 1:    #usuario cerró la ventana manualmente.
        break

cv2.destroyAllWindows()
video.release()