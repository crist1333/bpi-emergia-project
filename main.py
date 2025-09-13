#!/usr/bin/env python3
"""
BPI Contact Center Emergia - Main Entry Point
============================================

Punto de entrada principal para el proyecto de simulación y análisis 
de Contact Center desarrollado para Emergia.

Autor: Consultor BPI Senior
Fecha: Septiembre 2024
Versión: 2.0.0
"""

import sys
import os
import argparse
import logging
from pathlib import Path

# Agregar el directorio del proyecto al path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def setup_logging():
    """Configurar logging del proyecto"""
    log_dir = project_root / "logs"
    log_dir.mkdir(exist_ok=True)
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_dir / 'main.log'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

def run_simulator():
    """Ejecutar el simulador de datos"""
    logger.info("Iniciando simulador de Contact Center...")
    
    try:
        # Importar el simulador
        sys.path.append(str(project_root / "simulacion-datos"))
        from contact_center_simulator import ContactCenterSimulator
        
        # Crear y ejecutar simulador
        simulator = ContactCenterSimulator()
        logger.info("Simulador creado exitosamente")
        
        # Ejecutar simulación
        logger.info("Ejecutando simulación de Contact Center...")
        simulator.run_simulation()
        
        # Generar reporte resumen
        summary = simulator.generate_summary_report()
        logger.info(f"Simulación completada: {summary['total_calls']} llamadas generadas")
        return True
        
    except ImportError as e:
        logger.error(f"Error importando simulador: {e}")
        return False
    except Exception as e:
        logger.error(f"Error ejecutando simulador: {e}")
        return False

def run_dashboard():
    """Ejecutar el dashboard web"""
    logger.info("Iniciando dashboard...")
    
    try:
        import streamlit
        dashboard_path = project_root / "dashboard"
        
        if not dashboard_path.exists():
            logger.error("Directorio dashboard no encontrado")
            return False
            
        logger.info("Dashboard disponible - ejecutar con: streamlit run dashboard/app.py")
        return True
        
    except ImportError:
        logger.error("Streamlit no está instalado")
        return False

def run_tests():
    """Ejecutar tests del proyecto"""
    logger.info("Ejecutando tests...")
    
    try:
        import pytest
        test_dir = project_root / "tests"
        
        if not test_dir.exists():
            logger.error("Directorio tests no encontrado")
            return False
            
        # Ejecutar tests
        result = pytest.main([str(test_dir), "-v"])
        return result == 0
        
    except ImportError:
        logger.error("Pytest no está instalado")
        return False

def show_status():
    """Mostrar estado del proyecto"""
    print("\n" + "="*50)
    print("BPI Contact Center Emergia - Estado del Proyecto")
    print("="*50)
    
    # Verificar directorios
    directories = [
        "simulacion-datos", "dashboard", "tests", "reportes", 
        "data", "logs", "documentacion"
    ]
    
    for dir_name in directories:
        dir_path = project_root / dir_name
        status = "[OK]" if dir_path.exists() else "[--]"
        print(f"{status} {dir_name}/")
    
    # Verificar archivos principales
    files = [
        "requirements.txt", "README.md", 
        "simulacion-datos/contact_center_simulator.py",
        "tests/test_suite.py"
    ]
    
    print("\nArchivos principales:")
    for file_name in files:
        file_path = project_root / file_name
        status = "[OK]" if file_path.exists() else "[--]"
        print(f"{status} {file_name}")
    
    # Verificar dependencias
    print("\nDependencias críticas:")
    critical_deps = ["pandas", "numpy", "matplotlib", "flask", "streamlit"]
    
    for dep in critical_deps:
        try:
            __import__(dep)
            print(f"[OK] {dep}")
        except ImportError:
            print(f"[--] {dep}")
    
    print("\n" + "="*50)
    print("Comandos disponibles:")
    print("  python main.py --simulate    # Ejecutar simulador")
    print("  python main.py --dashboard   # Iniciar dashboard") 
    print("  python main.py --test        # Ejecutar tests")
    print("  python main.py --status      # Mostrar este estado")
    print("="*50 + "\n")

def main():
    """Función principal"""
    global logger
    logger = setup_logging()
    
    parser = argparse.ArgumentParser(
        description="BPI Contact Center Emergia - Sistema de Simulación y Análisis"
    )
    parser.add_argument("--simulate", action="store_true", 
                       help="Ejecutar simulador de datos")
    parser.add_argument("--dashboard", action="store_true",
                       help="Iniciar dashboard web")
    parser.add_argument("--test", action="store_true",
                       help="Ejecutar suite de tests")
    parser.add_argument("--status", action="store_true",
                       help="Mostrar estado del proyecto")
    
    args = parser.parse_args()
    
    # Si no se especifica ningún argumento, mostrar estado
    if not any([args.simulate, args.dashboard, args.test, args.status]):
        args.status = True
    
    success = True
    
    if args.status:
        show_status()
    
    if args.simulate:
        success &= run_simulator()
    
    if args.dashboard:
        success &= run_dashboard()
    
    if args.test:
        success &= run_tests()
    
    if success:
        logger.info("Operación completada exitosamente")
        sys.exit(0)
    else:
        logger.error("Se encontraron errores durante la ejecución")
        sys.exit(1)

if __name__ == "__main__":
    main()