#!/usr/bin/env python3
"""
Comprehensive Test Suite for BPI Contact Center Project
======================================================

Suite completa de pruebas para validar todos los componentes del sistema
de optimización de Contact Center. Incluye pruebas unitarias, integración
y validación de métricas.

Autor: Consultor BPI Senior
Fecha: Septiembre 2024
"""

import unittest
import sys
import os
import json
import datetime
import pandas as pd
import numpy as np
from unittest.mock import Mock, patch, MagicMock
from dataclasses import asdict
import tempfile
import shutil

# Agregar el directorio padre al path para importar módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Importar módulos del proyecto
try:
    from simulacion_datos.contact_center_simulator import (
        ContactCenterSimulator, CallMetrics, DailyAggregates
    )
except ImportError:
    print("Warning: No se pudo importar contact_center_simulator")
    ContactCenterSimulator = None

class TestContactCenterSimulator(unittest.TestCase):
    """Pruebas para el simulador de Contact Center"""
    
    def setUp(self):
        """Configuración inicial para cada prueba"""
        if ContactCenterSimulator is None:
            self.skipTest("ContactCenterSimulator no disponible")
        
        self.simulator = ContactCenterSimulator(
            start_date=datetime.date(2024, 1, 1),
            days=7  # Una semana para pruebas rápidas
        )
        self.test_date = datetime.date(2024, 1, 15)
    
    def test_simulator_initialization(self):
        """Prueba inicialización correcta del simulador"""
        self.assertEqual(self.simulator.days, 7)
        self.assertEqual(len(self.simulator.centers), 5)
        self.assertIn('Medellín', self.simulator.centers)
        self.assertIn('Manizales', self.simulator.centers)
        
        # Verificar distribución de tipos de consulta suma 100%
        total_probability = sum(self.simulator.queue_types.values())
        self.assertAlmostEqual(total_probability, 1.0, places=3)
    
    def test_call_volume_generation(self):
        """Prueba generación de volumen de llamadas"""
        # Probar diferentes centros y horas
        volume_medellin_peak = self.simulator.generate_call_volume(
            self.test_date, 10, 'Medellín'  # Hora pico
        )
        volume_medellin_low = self.simulator.generate_call_volume(
            self.test_date, 21, 'Medellín'  # Hora baja
        )
        
        # Verificar que hora pico tiene más volumen que hora baja
        self.assertGreater(volume_medellin_peak, volume_medellin_low)
        
        # Verificar rangos razonables
        self.assertGreaterEqual(volume_medellin_peak, 5)
        self.assertLessEqual(volume_medellin_peak, 200)
    
    def test_wait_time_generation(self):
        """Prueba generación de tiempos de espera"""
        # Diferentes tipos de consulta
        wait_tecnico = self.simulator.generate_wait_time('Técnico', 10, 50)
        wait_info = self.simulator.generate_wait_time('Información', 10, 50)
        
        # Verificar que reclamos generalmente toma más tiempo que información
        avg_tecnico = np.mean([
            self.simulator.generate_wait_time('Técnico', 10, 50) 
            for _ in range(100)
        ])
        avg_info = np.mean([
            self.simulator.generate_wait_time('Información', 10, 50) 
            for _ in range(100)
        ])
        
        self.assertGreater(avg_tecnico, avg_info)
        
        # Verificar rangos razonables (15 segundos a 30 minutos)
        self.assertGreaterEqual(wait_tecnico, 15)
        self.assertLessEqual(wait_tecnico, 1800)
    
    def test_call_duration_generation(self):
        """Prueba generación de duración de llamadas"""
        # Llamada resuelta vs no resuelta
        duration_resolved = self.simulator.generate_call_duration('Técnico', True)
        duration_unresolved = self.simulator.generate_call_duration('Técnico', False)
        
        # Verificar rangos (1 minuto a 2 horas)
        self.assertGreaterEqual(duration_resolved, 60)
        self.assertLessEqual(duration_resolved, 7200)
        
        # Promedio para verificar que no resueltas son más cortas
        avg_resolved = np.mean([
            self.simulator.generate_call_duration('Técnico', True) 
            for _ in range(50)
        ])
        avg_unresolved = np.mean([
            self.simulator.generate_call_duration('Técnico', False) 
            for _ in range(50)
        ])
        
        self.assertGreater(avg_resolved, avg_unresolved)
    
    def test_fcr_probability_calculation(self):
        """Prueba cálculo de probabilidad FCR"""
        # Agente eficiente vs ineficiente
        fcr_high_eff = self.simulator.calculate_fcr_probability(
            'Comercial', 90, 'medium'
        )
        fcr_low_eff = self.simulator.calculate_fcr_probability(
            'Comercial', 60, 'medium'
        )
        
        self.assertGreater(fcr_high_eff, fcr_low_eff)
        
        # Verificar rangos (30% a 98%)
        self.assertGreaterEqual(fcr_high_eff, 0.3)
        self.assertLessEqual(fcr_high_eff, 0.98)
        
        # Información debería tener mayor FCR que Reclamos
        fcr_info = self.simulator.calculate_fcr_probability(
            'Información', 80, 'medium'
        )
        fcr_reclamos = self.simulator.calculate_fcr_probability(
            'Reclamos', 80, 'medium'
        )
        
        self.assertGreater(fcr_info, fcr_reclamos)
    
    def test_csat_score_calculation(self):
        """Prueba cálculo de score CSAT"""
        # Llamada rápida y resuelta vs lenta y no resuelta
        csat_good = self.simulator.calculate_csat_score(
            wait_time=60, call_duration=180, 
            resolved_first_call=True, queue_type='Información'
        )
        csat_bad = self.simulator.calculate_csat_score(
            wait_time=600, call_duration=900, 
            resolved_first_call=False, queue_type='Reclamos'
        )
        
        self.assertGreater(csat_good, csat_bad)
        
        # Verificar rangos (1.0 a 5.0)
        self.assertGreaterEqual(csat_good, 1.0)
        self.assertLessEqual(csat_good, 5.0)
        self.assertGreaterEqual(csat_bad, 1.0)
        self.assertLessEqual(csat_bad, 5.0)
    
    def test_agent_efficiency_generation(self):
        """Prueba generación de eficiencia de agentes"""
        # Diferentes horas del día
        eff_morning = self.simulator.generate_agent_efficiency(9, 'Comercial')
        eff_late = self.simulator.generate_agent_efficiency(22, 'Comercial')
        
        # Promedios para verificar tendencias
        avg_morning = np.mean([
            self.simulator.generate_agent_efficiency(9, 'Comercial') 
            for _ in range(50)
        ])
        avg_late = np.mean([
            self.simulator.generate_agent_efficiency(22, 'Comercial') 
            for _ in range(50)
        ])
        
        self.assertGreater(avg_morning, avg_late)  # Fatiga hacia el final del día
        
        # Verificar rangos (60% a 98%)
        self.assertGreaterEqual(eff_morning, 60)
        self.assertLessEqual(eff_morning, 98)
    
    def test_abandon_probability_calculation(self):
        """Prueba cálculo de probabilidad de abandono"""
        # Tiempo corto vs largo
        abandon_short = self.simulator.calculate_abandon_probability(
            wait_time=60, queue_type='Información'
        )
        abandon_long = self.simulator.calculate_abandon_probability(
            wait_time=600, queue_type='Información'
        )
        
        self.assertGreater(abandon_long, abandon_short)
        
        # Verificar rangos (0 a 50%)
        self.assertGreaterEqual(abandon_short, 0.0)
        self.assertLessEqual(abandon_long, 0.5)
    
    def test_single_call_generation(self):
        """Prueba generación de llamada individual"""
        timestamp = datetime.datetime(2024, 1, 15, 10, 30, 0)
        call = self.simulator.generate_single_call(
            timestamp=timestamp,
            center='Medellín',
            call_id='TEST_001',
            hour_volume=100
        )
        
        # Verificar estructura del objeto
        self.assertIsInstance(call, CallMetrics)
        self.assertEqual(call.center, 'Medellín')
        self.assertEqual(call.call_id, 'TEST_001')
        self.assertIn(call.queue_type, self.simulator.queue_types.keys())
        
        # Verificar rangos de métricas
        if not call.abandoned:
            self.assertGreater(call.call_duration, 0)
            self.assertGreaterEqual(call.customer_satisfaction, 1.0)
            self.assertLessEqual(call.customer_satisfaction, 5.0)
            self.assertGreaterEqual(call.agent_efficiency, 60)
            self.assertLessEqual(call.agent_efficiency, 98)
    
    def test_daily_data_generation(self):
        """Prueba generación de datos diarios completos"""
        calls = self.simulator.generate_daily_data(self.test_date)
        
        # Verificar que se generaron llamadas
        self.assertGreater(len(calls), 0)
        
        # Verificar que todas las llamadas son del día correcto
        for call in calls[:10]:  # Verificar solo primeras 10 para velocidad
            self.assertEqual(call.timestamp.date(), self.test_date)
        
        # Verificar distribución de centros
        centers_in_calls = set(call.center for call in calls)
        self.assertTrue(len(centers_in_calls) > 1)  # Al menos 2 centros
    
    def test_daily_aggregates_calculation(self):
        """Prueba cálculo de agregados diarios"""
        # Generar datos de prueba
        calls = self.simulator.generate_daily_data(self.test_date)
        aggregates = self.simulator.calculate_daily_aggregates(calls, self.test_date)
        
        # Verificar que se calcularon agregados para múltiples centros
        self.assertGreater(len(aggregates), 0)
        
        # Verificar estructura de agregados
        for center, agg in aggregates.items():
            self.assertIsInstance(agg, DailyAggregates)
            self.assertEqual(agg.center, center)
            self.assertEqual(agg.date, self.test_date)
            
            # Verificar rangos de métricas
            self.assertGreaterEqual(agg.total_calls, 0)
            self.assertGreaterEqual(agg.fcr_rate, 0)
            self.assertLessEqual(agg.fcr_rate, 100)
            self.assertGreaterEqual(agg.avg_csat, 1.0)
            self.assertLessEqual(agg.avg_csat, 5.0)
    
    def test_simulation_execution(self):
        """Prueba ejecución completa de simulación"""
        # Simulación corta para testing
        short_simulator = ContactCenterSimulator(days=2)
        short_simulator.run_simulation()
        
        # Verificar que se generaron datos
        self.assertGreater(len(short_simulator.call_data), 0)
        self.assertGreater(len(short_simulator.daily_aggregates), 0)
        
        # Verificar consistencia temporal
        dates_in_calls = set(call.timestamp.date() for call in short_simulator.call_data)
        dates_in_aggregates = set(agg.date for agg in short_simulator.daily_aggregates)
        
        # Debería haber datos para los días simulados
        self.assertLessEqual(len(dates_in_calls), 2)
        self.assertGreater(len(dates_in_aggregates), 0)
    
    def test_data_validation(self):
        """Prueba validación de calidad de datos"""
        # Generar datos pequeños para testing
        test_simulator = ContactCenterSimulator(days=3)
        test_simulator.run_simulation()
        
        validations = test_simulator.validate_data()
        
        # Verificar que se ejecutaron validaciones
        self.assertIn('has_data', validations)
        self.assertTrue(validations['has_data'])
        
        # Verificar validaciones básicas
        self.assertIn('wait_times_in_range', validations)
        self.assertIn('csat_in_range', validations)
        
        # La mayoría de validaciones deberían pasar
        passed_validations = sum(1 for v in validations.values() if v)
        total_validations = len(validations)
        pass_rate = passed_validations / total_validations
        
        self.assertGreater(pass_rate, 0.7)  # Al menos 70% validaciones pasan
    
    def test_export_functionality(self):
        """Prueba funcionalidad de exportación"""
        # Usar directorio temporal
        with tempfile.TemporaryDirectory() as temp_dir:
            test_simulator = ContactCenterSimulator(days=1)
            test_simulator.run_simulation()
            
            # Probar exportación JSON
            json_file = os.path.join(temp_dir, 'test_data.json')
            test_simulator.export_to_json(json_file)
            
            self.assertTrue(os.path.exists(json_file))
            
            # Verificar contenido JSON
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.assertIn('metadata', data)
            self.assertIn('calls', data)
            self.assertIn('daily_aggregates', data)
            
            # Probar exportación CSV
            csv_file = os.path.join(temp_dir, 'test_calls.csv')
            test_simulator.export_to_csv(csv_file)
            
            self.assertTrue(os.path.exists(csv_file))
    
    def test_summary_report_generation(self):
        """Prueba generación de reporte resumen"""
        test_simulator = ContactCenterSimulator(days=2)
        test_simulator.run_simulation()
        
        summary = test_simulator.generate_summary_report()
        
        # Verificar estructura del reporte
        self.assertIn('simulation_period', summary)
        self.assertIn('overall_metrics', summary)
        self.assertIn('by_center', summary)
        self.assertIn('by_queue_type', summary)
        
        # Verificar métricas globales
        overall = summary['overall_metrics']
        self.assertGreater(overall['total_calls'], 0)
        self.assertGreaterEqual(overall['overall_csat'], 1.0)
        self.assertLessEqual(overall['overall_csat'], 5.0)


class TestDashboardFunctionality(unittest.TestCase):
    """Pruebas para funcionalidad del dashboard"""
    
    def setUp(self):
        """Configuración para pruebas de dashboard"""
        self.dashboard_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'dashboard', 'index.html'
        )
    
    def test_dashboard_file_exists(self):
        """Verificar que el archivo del dashboard existe"""
        self.assertTrue(os.path.exists(self.dashboard_path))
    
    def test_dashboard_html_structure(self):
        """Verificar estructura básica del HTML"""
        with open(self.dashboard_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Verificar elementos esenciales
        self.assertIn('<html', content)
        self.assertIn('</html>', content)
        self.assertIn('Chart.js', content)
        self.assertIn('BPI Contact Center', content)
        
        # Verificar IDs de elementos importantes
        self.assertIn('id="totalCalls"', content)
        self.assertIn('id="avgWaitTime"', content)
        self.assertIn('id="fcrRate"', content)
        self.assertIn('id="csatScore"', content)
        
        # Verificar canvas para gráficos
        self.assertIn('id="callVolumeChart"', content)
        self.assertIn('id="consultationChart"', content)
    
    def test_dashboard_javascript_functions(self):
        """Verificar presencia de funciones JavaScript clave"""
        with open(self.dashboard_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Funciones principales
        self.assertIn('updateMetrics', content)
        self.assertIn('formatTime', content)
        self.assertIn('updateTrafficLight', content)
        self.assertIn('exportData', content)
        self.assertIn('generateReport', content)
    
    def test_dashboard_responsive_design(self):
        """Verificar elementos de diseño responsive"""
        with open(self.dashboard_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Media queries para responsive
        self.assertIn('@media', content)
        self.assertIn('max-width: 768px', content)
        
        # Meta viewport
        self.assertIn('viewport', content)
        self.assertIn('width=device-width', content)


class TestPerformance(unittest.TestCase):
    """Pruebas de rendimiento y escalabilidad"""
    
    def test_simulation_performance(self):
        """Prueba rendimiento de simulación con volumen medio"""
        if ContactCenterSimulator is None:
            self.skipTest("ContactCenterSimulator no disponible")
        
        import time
        
        start_time = time.time()
        
        # Simulación de 7 días (volumen medio)
        simulator = ContactCenterSimulator(days=7)
        simulator.run_simulation()
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        # Debería completarse en menos de 30 segundos
        self.assertLess(execution_time, 30)
        
        # Verificar que se generaron datos suficientes
        total_calls = len(simulator.call_data)
        self.assertGreater(total_calls, 1000)  # Al menos 1000 llamadas en 7 días
    
    def test_memory_efficiency(self):
        """Prueba eficiencia de memoria"""
        if ContactCenterSimulator is None:
            self.skipTest("ContactCenterSimulator no disponible")
        
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        memory_before = process.memory_info().rss / 1024 / 1024  # MB
        
        # Generar datos
        simulator = ContactCenterSimulator(days=5)
        simulator.run_simulation()
        
        memory_after = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = memory_after - memory_before
        
        # No debería usar más de 200MB adicionales
        self.assertLess(memory_increase, 200)
    
    def test_data_export_performance(self):
        """Prueba rendimiento de exportación de datos"""
        if ContactCenterSimulator is None:
            self.skipTest("ContactCenterSimulator no disponible")
        
        import time
        
        simulator = ContactCenterSimulator(days=3)
        simulator.run_simulation()
        
        with tempfile.TemporaryDirectory() as temp_dir:
            start_time = time.time()
            
            json_file = os.path.join(temp_dir, 'perf_test.json')
            simulator.export_to_json(json_file)
            
            export_time = time.time() - start_time
            
            # Exportación debería completarse en menos de 10 segundos
            self.assertLess(export_time, 10)
            
            # Verificar que el archivo se creó
            self.assertTrue(os.path.exists(json_file))


class TestDataIntegrity(unittest.TestCase):
    """Pruebas de integridad y consistencia de datos"""
    
    def setUp(self):
        if ContactCenterSimulator is None:
            self.skipTest("ContactCenterSimulator no disponible")
        
        self.simulator = ContactCenterSimulator(days=5)
        self.simulator.run_simulation()
    
    def test_temporal_consistency(self):
        """Verificar consistencia temporal de los datos"""
        # Verificar que todas las llamadas están dentro del rango de fechas
        start_date = self.simulator.start_date
        end_date = start_date + datetime.timedelta(days=self.simulator.days)
        
        for call in self.simulator.call_data:
            call_date = call.timestamp.date()
            self.assertGreaterEqual(call_date, start_date)
            self.assertLess(call_date, end_date)
    
    def test_business_logic_consistency(self):
        """Verificar consistencia de lógica de negocio"""
        for call in self.simulator.call_data[:100]:  # Muestra para velocidad
            # Llamadas abandonadas no deberían tener duración
            if call.abandoned:
                self.assertEqual(call.call_duration, 0)
                self.assertEqual(call.agent_id, "")
                self.assertEqual(call.agent_efficiency, 0)
            else:
                # Llamadas atendidas deberían tener métricas válidas
                self.assertGreater(call.call_duration, 0)
                self.assertNotEqual(call.agent_id, "")
                self.assertGreater(call.agent_efficiency, 0)
    
    def test_statistical_distributions(self):
        """Verificar que las distribuciones estadísticas son razonables"""
        if len(self.simulator.call_data) < 100:
            self.skipTest("Insuficientes datos para análisis estadístico")
        
        # Distribución de tipos de consulta
        queue_counts = {}
        for call in self.simulator.call_data:
            queue_counts[call.queue_type] = queue_counts.get(call.queue_type, 0) + 1
        
        total_calls = len(self.simulator.call_data)
        
        # Verificar que la distribución se acerca a la esperada
        for queue_type, expected_pct in self.simulator.queue_types.items():
            actual_pct = queue_counts.get(queue_type, 0) / total_calls
            # Permitir ±10% de variación
            self.assertLess(abs(actual_pct - expected_pct), 0.1)
    
    def test_correlation_analysis(self):
        """Verificar correlaciones esperadas en los datos"""
        answered_calls = [call for call in self.simulator.call_data if not call.abandoned]
        
        if len(answered_calls) < 50:
            self.skipTest("Insuficientes llamadas atendidas para análisis")
        
        # Extraer métricas para análisis
        wait_times = [call.wait_time for call in answered_calls]
        csat_scores = [call.customer_satisfaction for call in answered_calls]
        
        # Debería haber correlación negativa entre tiempo de espera y CSAT
        correlation = np.corrcoef(wait_times, csat_scores)[0, 1]
        self.assertLess(correlation, 0)  # Correlación negativa
    
    def test_aggregation_accuracy(self):
        """Verificar precisión de agregaciones"""
        # Calcular métricas manualmente y comparar con agregados
        for agg in self.simulator.daily_aggregates[:5]:  # Primeros 5 para velocidad
            # Filtrar llamadas del centro y fecha
            center_calls = [
                call for call in self.simulator.call_data
                if call.center == agg.center and call.timestamp.date() == agg.date
            ]
            
            # Verificar total de llamadas
            self.assertEqual(len(center_calls), agg.total_calls)
            
            # Verificar llamadas atendidas
            answered_calls = [call for call in center_calls if not call.abandoned]
            
            if answered_calls:
                # Verificar CSAT promedio
                manual_avg_csat = np.mean([call.customer_satisfaction for call in answered_calls])
                self.assertAlmostEqual(manual_avg_csat, agg.avg_csat, places=2)


class TestScenarios(unittest.TestCase):
    """Pruebas para escenarios especiales"""
    
    def test_peak_demand_scenario(self):
        """Probar escenario de pico de demanda"""
        if ContactCenterSimulator is None:
            self.skipTest("ContactCenterSimulator no disponible")
        
        # Importar función de escenarios
        try:
            from simulacion_datos.contact_center_simulator import create_scenarios
            
            base_simulator = ContactCenterSimulator(days=2)
            scenarios = create_scenarios(base_simulator)
            
            if 'peak_demand' in scenarios:
                peak_sim = scenarios['peak_demand']
                peak_sim.run_simulation()
                
                # Verificar que se generaron datos
                self.assertGreater(len(peak_sim.call_data), 0)
                
                # En picos debería haber más llamadas en horas específicas
                peak_hours_calls = [
                    call for call in peak_sim.call_data
                    if call.timestamp.hour in [10, 11, 14, 15, 16]
                ]
                
                total_calls = len(peak_sim.call_data)
                peak_percentage = len(peak_hours_calls) / total_calls
                
                # Debería haber concentración en horas pico
                self.assertGreater(peak_percentage, 0.3)
        
        except ImportError:
            self.skipTest("Función create_scenarios no disponible")
    
    def test_empty_data_handling(self):
        """Probar manejo de datos vacíos"""
        if ContactCenterSimulator is None:
            self.skipTest("ContactCenterSimulator no disponible")
        
        empty_simulator = ContactCenterSimulator(days=0)
        
        # Validación debería manejar datos vacíos
        validations = empty_simulator.validate_data()
        self.assertIn('has_data', validations)
        self.assertFalse(validations['has_data'])
        
        # Reporte debería manejar datos vacíos
        summary = empty_simulator.generate_summary_report()
        self.assertEqual(summary, {})


class TestErrorHandling(unittest.TestCase):
    """Pruebas de manejo de errores"""
    
    def test_invalid_date_range(self):
        """Probar manejo de rangos de fecha inválidos"""
        if ContactCenterSimulator is None:
            self.skipTest("ContactCenterSimulator no disponible")
        
        # Días negativos debería manejarse apropiadamente
        with self.assertRaises((ValueError, AssertionError)):
            simulator = ContactCenterSimulator(days=-1)
    
    def test_file_write_permissions(self):
        """Probar manejo de errores de escritura de archivos"""
        if ContactCenterSimulator is None:
            self.skipTest("ContactCenterSimulator no disponible")
        
        simulator = ContactCenterSimulator(days=1)
        simulator.run_simulation()
        
        # Intentar escribir a directorio no existente
        invalid_path = "/invalid/path/that/does/not/exist/data.json"
        
        with self.assertRaises((OSError, FileNotFoundError, PermissionError)):
            simulator.export_to_json(invalid_path)


def run_performance_benchmark():
    """Ejecutar benchmark de rendimiento completo"""
    print("\n" + "="*50)
    print("BENCHMARK DE RENDIMIENTO")
    print("="*50)
    
    if ContactCenterSimulator is None:
        print("❌ ContactCenterSimulator no disponible para benchmark")
        return
    
    import time
    
    # Test 1: Simulación pequeña (1 día)
    print("\n1. Simulación pequeña (1 día)...")
    start = time.time()
    sim_small = ContactCenterSimulator(days=1)
    sim_small.run_simulation()
    time_small = time.time() - start
    print(f"   ⏱️  Tiempo: {time_small:.2f}s")
    print(f"   📊 Llamadas: {len(sim_small.call_data):,}")
    
    # Test 2: Simulación media (7 días)
    print("\n2. Simulación media (7 días)...")
    start = time.time()
    sim_medium = ContactCenterSimulator(days=7)
    sim_medium.run_simulation()
    time_medium = time.time() - start
    print(f"   ⏱️  Tiempo: {time_medium:.2f}s")
    print(f"   📊 Llamadas: {len(sim_medium.call_data):,}")
    
    # Test 3: Simulación grande (30 días)
    print("\n3. Simulación grande (30 días)...")
    start = time.time()
    sim_large = ContactCenterSimulator(days=30)
    sim_large.run_simulation()
    time_large = time.time() - start
    print(f"   ⏱️  Tiempo: {time_large:.2f}s")
    print(f"   📊 Llamadas: {len(sim_large.call_data):,}")
    
    # Test 4: Exportación
    print("\n4. Exportación de datos...")
    with tempfile.TemporaryDirectory() as temp_dir:
        start = time.time()
        sim_large.export_to_json(os.path.join(temp_dir, 'benchmark.json'))
        time_export = time.time() - start
        print(f"   ⏱️  Tiempo exportación: {time_export:.2f}s")
    
    # Resumen
    print("\n" + "="*50)
    print("RESUMEN BENCHMARK")
    print("="*50)
    print(f"📈 Escalabilidad tiempo: {time_large/time_small:.1f}x para {30}x datos")
    print(f"⚡ Throughput: {len(sim_large.call_data)/time_large:.0f} llamadas/segundo")
    print(f"💾 Exportación: {len(sim_large.call_data)/time_export:.0f} llamadas/segundo")


def main():
    """Función principal para ejecutar todas las pruebas"""
    # Configurar logging para pruebas
    import logging
    logging.basicConfig(level=logging.WARNING)
    
    # Crear suite de pruebas
    test_suite = unittest.TestSuite()
    
    # Agregar clases de prueba
    test_classes = [
        TestContactCenterSimulator,
        TestDashboardFunctionality,
        TestPerformance,
        TestDataIntegrity,
        TestScenarios,
        TestErrorHandling
    ]
    
    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        test_suite.addTests(tests)
    
    # Ejecutar pruebas
    runner = unittest.TextTestRunner(
        verbosity=2,
        buffer=True,
        failfast=False
    )
    
    print("🧪 Ejecutando Suite de Pruebas BPI Contact Center")
    print("="*60)
    
    result = runner.run(test_suite)
    
    # Reporte final
    print("\n" + "="*60)
    print("📊 REPORTE FINAL DE PRUEBAS")
    print("="*60)
    print(f"✅ Pruebas exitosas: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"❌ Pruebas fallidas: {len(result.failures)}")
    print(f"⚠️  Errores: {len(result.errors)}")
    print(f"⏭️  Omitidas: {len(result.skipped)}")
    
    success_rate = ((result.testsRun - len(result.failures) - len(result.errors)) / 
                   result.testsRun * 100) if result.testsRun > 0 else 0
    print(f"📈 Tasa de éxito: {success_rate:.1f}%")
    
    # Ejecutar benchmark si todas las pruebas pasaron
    if len(result.failures) == 0 and len(result.errors) == 0:
        run_performance_benchmark()
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)