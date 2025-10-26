#!/usr/bin/env python3
"""
Prototipo básico - Solo lee tabla ARP
"""

import subprocess
import re
import socket
import json
from typing import List, Dict
from datetime import datetime
import argparse

def save_devices(devs_by_mac: Dict[str, Dict], filename='devices.json'):
    try:
        with open(filename, 'w') as f:
            json.dump(devs_by_mac, f, indent=2)
            return True
    except Exception as e:
        print(f"Error al guardar dispositivos: {e}")
    return False


def load_devices(filename='devices.json') -> Dict[str, Dict]:
    try:
        with open(filename, 'r') as f:
            return json.load(f)   
    except FileNotFoundError:
        print(f"Archivo {filename} no encontrado")
        return {}
    except Exception as e:
        print(f"Error al cargar dispositivos: {e}")
        return {}

def identify_device_type(mac):
    """
    Identifica el tipo de dispositivo por MAC vendor
    
    Args:
        mac: Dirección MAC (ej: "b8:27:eb:12:34:56")
    
    Returns:
        String con el tipo de dispositivo
    """
    mac_prefix = mac[:8].upper()
    
    # Raspberry Pi vendors
    rpi_vendors = ["B8:27:EB", "DC:A6:32", "E4:5F:01"]
    
    # Unihiker vendors (agregar el MAC real de tu Unihiker)
    unihiker_vendors = ["XX:XX:XX"]  # TODO: Cambiar por el real
    
    # Otros vendors conocidos
    if mac_prefix in rpi_vendors:
        return "Raspberry Pi"
    elif mac_prefix in unihiker_vendors:
        return "Unihiker"
    elif mac_prefix == "FF:FF:FF":
        return "Broadcast"
    elif mac_prefix.startswith("01:00:5E"):
        return "Multicast"
    elif mac_prefix == "D8:A0:E8":
        return "Router/Gateway"
    else:
        return "Unknown"

def test_ssh(ip, port=22, timeout=3):
    """
    Prueba si SSH está disponible en una IP
    
    Args:
        ip: Dirección IP a probar
        port: Puerto SSH (default 22)
        timeout: Timeout en segundos
    
    Returns:
        True si SSH está disponible, False si no
    """
    try:
        # Crear socket TCP
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        # help(sock.settimeout)
        # Intentar conectar al puerto SSH
        result = sock.connect_ex((ip, port))
        # print(dir(socket.socket)) -> para ver los métodos y atributos del socket
        # print(socket.gettimeout()) -> para ver el timeout del socket
        # Cerrar socket

        sock.close()
        
        # Si result es 0, el puerto está abierto
        return result == 0
        
    except Exception as e:
        print(f"Error probando SSH en {ip}: {e}")
        return False


def mainBasic():
    print("Escaneo dispositivos con Subprocess")
    devices = []
    res = subprocess.run(['ls', '-la'], capture_output=True)
    print("Código:", res.returncode)  # 0 si todo OK
    print(res.stdout)

def read_arp_table():
    """
    Lee la tabla ARP del sistema y retorna lista de dispositivos
    
    Returns:
        Lista de diccionarios con info de cada dispositivo
    """
    devices = []
    
    try:
        # Ejecutar comando arp -a
        result = subprocess.run(['arp', '-a'], capture_output=True, text=True, timeout=10)
        
        if result.returncode != 0:
            print(f"Error ejecutando arp: {result.stderr}")
            return devices



        # Parsear cada línea
        for line in result.stdout.splitlines():
            # Formato típico: ? (192.168.1.100) at b8:27:eb:12:34:56 on en0
            match = re.search(r'\(([^)]+)\) at ([a-f0-9:]+)', line)
            if match:
                ip = match.group(1)
                mac = match.group(2)
                
                # Extraer hostname (si existe)
                hostname_match = re.search(r'^([^(]+)', line)
                hostname = hostname_match.group(1).strip() if hostname_match else "unknown"
                
                devices.append({
                    'ip': ip,
                    'mac': mac,
                    'hostname': hostname,
                    'ssh_available': False
                })
        
        return devices
        
    except Exception as e:
        print(f"Error: {e}")
        return devices

def main(persist_data=False):
    """Función principal del prototipo"""
    mode = "persistente" if persist_data else "solo visualización"
    print(f"🔍 Escaneando dispositivos en la red (modo {mode})...")
    
    devices = read_arp_table()
    
    if not devices:
        print("❌ No se encontraron dispositivos")
        return
    
    print(f"\n✅ Encontrados {len(devices)} dispositivos:")
    print("-" * 80)
    print(f"{'IP':15} {'MAC':17} {'Tipo':15} {'SSH':4} {'Hostname'}")
    print("-" * 80)
    
    # Contadores
    rpi_count = 0
    unihiker_count = 0
    router_count = 0
    ssh_count = 0
    
    print("🔍 Probando SSH en cada dispositivo...")
    
    if persist_data:
        db = load_devices()
    else:
        db = {}
    

    for device in devices:
        device_type = identify_device_type(device['mac'])
        
        # Probar SSH (solo en IPs válidas, no multicast)
        ssh_available = False
        if not device['ip'].startswith('224.') and not device['ip'].startswith('239.'):
            ssh_available = test_ssh(device['ip'])
            if ssh_available:
                device['ssh_available'] = True
                ssh_count += 1
        
        # Contar tipos
        if device_type == "Raspberry Pi":
            rpi_count += 1
        elif device_type == "Unihiker":
            unihiker_count += 1
        elif device_type == "Router/Gateway":
            router_count += 1
        
        ssh_indicator = "✓" if ssh_available else "✗"
        print(f"{device['ip']:15} {device['mac']:17} {device_type:15} {ssh_indicator:4} {device['hostname']}")

        mac = device['mac'].lower()
        entry = db.get(mac)
        if entry:
            entry['last_seen'] = datetime.now().isoformat()
            entry['ip'] = device['ip']
            entry['ssh_available'] = device['ssh_available']
        else:
            entry = {
                'ip': device['ip'],
                'mac': mac,
                'hostname': device['hostname'],
                'tipo': device_type,
                'ssh_available': device['ssh_available'],
                'first_seen': datetime.now().isoformat(),
                'last_seen': datetime.now().isoformat(),
            }

        db[mac] = entry


    # Resumen
    print("-" * 80)
    print(f"📊 Resumen:")
    print(f"  • Raspberry Pi: {rpi_count}")
    print(f"  • Unihiker: {unihiker_count}")
    print(f"  • Router/Gateway: {router_count}")
    print(f"  • SSH disponible: {ssh_count}")
    print(f"  • Total: {len(devices)}")

    if persist_data:
        save_devices(db)


if __name__ == "__main__":
    import sys
    persist = False
    if len(sys.argv) > 1 and sys.argv[1] == '--save':
        persist = True
    
    main(persist)
