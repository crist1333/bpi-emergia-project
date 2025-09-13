#!/usr/bin/env python3
"""
Contact Center Data Simulator
============================

Simulador completo de datos para Contact Center con patrones realistas,
estacionalidad y variabilidad. Diseñado para el proyecto BPI Emergia.

Autor: Consultor BPI Senior
Fecha: Septiembre 2024
"""

import json
import random
import datetime
import math
import pandas as pd
import numpy as np
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
import argparse
import logging

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/simulator.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

@dataclass
class CallMetrics:
    """Clase para almacenar métricas de una llamada individual"""
    timestamp: datetime.datetime
    call_id: str
    center: str
    queue_type: str
    wait_time: float  # segundos
    call_duration: float  # segundos
    resolved_first_call: bool
    customer_satisfaction: float  # 1-5
    agent_id: str
    agent_efficiency: float  # 0-100%
    abandoned: bool
    interaction_type: str  # inbound, outbound, callback
    priority: str  # low, medium, high, urgent

@dataclass
class DailyAggregates:
    """Métricas agregadas diarias"""
    date: datetime.date
    center: str
    total_calls: int
    avg_wait_time: float
    avg_call_duration: float
    fcr_rate: float  # First Call Resolution %
    avg_csat: float
    efficiency: float
    abandon_rate: float
    peak_hour_volume: int
    off_peak_volume: int
    queue_distribution: Dict[str, int]

class ContactCenterSimulator:
    """Simulador principal del Contact Center"""
    
    def __init__(self, start_date: datetime.date = None, days: int = 90):
        """
        Inicializa el simulador
        
        Args:
            start_date: Fecha de inicio de la simulación
            days: Número de días a simular
        """
        self.start_date = start_date or datetime.date.today() - datetime.timedelta(days=days)
        self.days = days
        self.centers = ['Medellín', 'Manizales', 'Bogotá', 'Cali', 'Barranquilla']
        self.queue_types = {
            'Técnico': 0.35,
            'Comercial': 0.25,
            'Facturación': 0.20,
            'Reclamos': 0.15,
            'Información': 0.05
        }
        self.interaction_types = {
            'inbound': 0.75,
            'outbound': 0.15,
            'callback': 0.10
        }
        self.priority_levels = {
            'low': 0.40,
            'medium': 0.35,
            'high': 0.20,
            'urgent': 0.05
        }
        
        # Patrones por hora del día (factor multiplicador)
        self.hourly_patterns = {
            8: 0.6, 9: 1.2, 10: 1.8, 11: 1.9, 12: 1.5,
            13: 1.0, 14: 1.6, 15: 1.7, 16: 1.8, 17: 1.4,
            18: 1.0, 19: 0.7, 20: 0.4, 21: 0.2, 22: 0.1
        }
        
        # Patrones por día de la semana (factor multiplicador)
        self.weekly_patterns = {
            0: 1.2,  # Lunes
            1: 1.3,  # Martes
            2: 1.4,  # Miércoles
            3: 1.3,  # Jueves
            4: 1.1,  # Viernes
            5: 0.7,  # Sábado
            6: 0.5   # Domingo
        }
        
        # Patrones estacionales (factor multiplicador por mes)
        self.seasonal_patterns = {
            1: 1.2, 2: 1.0, 3: 1.1, 4: 1.0, 5: 1.0, 6: 0.9,
            7: 0.8, 8: 0.9, 9: 1.1, 10: 1.2, 11: 1.4, 12: 1.5
        }
        
        self.call_data: List[CallMetrics] = []
        self.daily_aggregates: List[DailyAggregates] = []
        
    def generate_call_volume(self, date: datetime.date, hour: int, center: str) -> int:
        """
        Genera el volumen de llamadas para una hora específica
        
        Args:
            date: Fecha de la simulación
            hour: Hora del día (8-22)
            center: Centro de contacto
            
        Returns:
            Número de llamadas para esa hora
        """
        # Volumen base por centro
        base_volumes = {
            'Medellín': 800,
            'Manizales': 500,
            'Bogotá': 1200,
            'Cali': 600,
            'Barranquilla': 400
        }
        
        base = base_volumes.get(center, 500)
        
        # Aplicar patrones temporales
        weekly_factor = self.weekly_patterns.get(date.weekday(), 1.0)
        hourly_factor = self.hourly_patterns.get(hour, 0.1)
        seasonal_factor = self.seasonal_patterns.get(date.month, 1.0)
        
        # Factor de ruido aleatorio (-10% a +10%)
        noise_factor = 1 + random.uniform(-0.1, 0.1)
        
        volume = int(base * weekly_factor * hourly_factor * seasonal_factor * noise_factor / 24)
        
        # Asegurar mínimo de llamadas
        return max(volume, 5)
    
    def generate_wait_time(self, queue_type: str, hour: int, call_volume: int) -> float:
        """
        Genera tiempo de espera basado en tipo de cola y volumen
        
        Args:
            queue_type: Tipo de consulta
            hour: Hora del día
            call_volume: Volumen de llamadas en esa hora
            
        Returns:
            Tiempo de espera en segundos
        """
        # Tiempos base por tipo de consulta (segundos)
        base_wait_times = {
            'Técnico': 180,
            'Comercial': 120,
            'Facturación': 90,
            'Reclamos': 240,
            'Información': 60
        }
        
        base_wait = base_wait_times.get(queue_type, 120)
        
        # Factor de congestión basado en volumen
        congestion_factor = 1 + (call_volume / 100) * 0.5
        
        # Factor de eficiencia por hora (mejor en horas pico)
        efficiency_factor = 1.2 - (self.hourly_patterns.get(hour, 0.5) * 0.4)
        
        wait_time = base_wait * congestion_factor * efficiency_factor
        
        # Distribución exponencial para realismo
        return max(15, np.random.exponential(wait_time))
    
    def generate_call_duration(self, queue_type: str, resolved_first_call: bool) -> float:
        """
        Genera duración de llamada basada en tipo y resolución
        
        Args:
            queue_type: Tipo de consulta
            resolved_first_call: Si se resolvió en primera llamada
            
        Returns:
            Duración en segundos
        """
        # Duraciones base por tipo (segundos)
        base_durations = {
            'Técnico': 420,
            'Comercial': 300,
            'Facturación': 240,
            'Reclamos': 480,
            'Información': 120
        }
        
        base_duration = base_durations.get(queue_type, 300)
        
        # Si no se resuelve en primera llamada, es más corto
        if not resolved_first_call:
            base_duration *= 0.7
        
        # Distribución log-normal para realismo
        return max(60, np.random.lognormal(np.log(base_duration), 0.4))
    
    def calculate_fcr_probability(self, queue_type: str, agent_efficiency: float, 
                                 priority: str) -> float:
        """
        Calcula probabilidad de resolución en primera llamada
        
        Args:
            queue_type: Tipo de consulta
            agent_efficiency: Eficiencia del agente (0-100)
            priority: Prioridad de la llamada
            
        Returns:
            Probabilidad de FCR (0-1)
        """
        # Probabilidades base por tipo
        base_fcr = {
            'Técnico': 0.75,
            'Comercial': 0.90,
            'Facturación': 0.85,
            'Reclamos': 0.65,
            'Información': 0.95
        }
        
        base_prob = base_fcr.get(queue_type, 0.8)
        
        # Ajuste por eficiencia del agente
        efficiency_boost = (agent_efficiency - 50) / 500  # -0.1 a +0.1
        
        # Ajuste por prioridad
        priority_adjustments = {
            'low': 0.05,
            'medium': 0.0,
            'high': -0.05,
            'urgent': -0.1
        }
        
        priority_adjustment = priority_adjustments.get(priority, 0.0)
        
        final_prob = base_prob + efficiency_boost + priority_adjustment
        return max(0.3, min(0.98, final_prob))
    
    def calculate_csat_score(self, wait_time: float, call_duration: float, 
                           resolved_first_call: bool, queue_type: str) -> float:
        """
        Calcula score de satisfacción del cliente
        
        Args:
            wait_time: Tiempo de espera en segundos
            call_duration: Duración de llamada en segundos
            resolved_first_call: Si se resolvió en primera llamada
            queue_type: Tipo de consulta
            
        Returns:
            Score CSAT (1-5)
        """
        # Score base
        base_score = 4.0
        
        # Penalización por tiempo de espera
        if wait_time > 300:  # 5 minutos
            base_score -= 0.8
        elif wait_time > 180:  # 3 minutos
            base_score -= 0.4
        elif wait_time > 120:  # 2 minutos
            base_score -= 0.2
        
        # Penalización por duración larga
        duration_threshold = {
            'Técnico': 600,
            'Comercial': 450,
            'Facturación': 360,
            'Reclamos': 720,
            'Información': 180
        }
        
        if call_duration > duration_threshold.get(queue_type, 400):
            base_score -= 0.3
        
        # Bonus por FCR
        if resolved_first_call:
            base_score += 0.5
        else:
            base_score -= 0.8
        
        # Variabilidad aleatoria
        base_score += random.uniform(-0.3, 0.3)
        
        return max(1.0, min(5.0, base_score))
    
    def generate_agent_efficiency(self, hour: int, queue_type: str) -> float:
        """
        Genera eficiencia del agente basada en hora y especialización
        
        Args:
            hour: Hora del día
            queue_type: Tipo de consulta
            
        Returns:
            Eficiencia del agente (0-100)
        """
        # Eficiencia base por especialización
        base_efficiency = {
            'Técnico': 85,
            'Comercial': 90,
            'Facturación': 88,
            'Reclamos': 82,
            'Información': 92
        }
        
        base = base_efficiency.get(queue_type, 85)
        
        # Factor de fatiga por hora
        fatigue_factors = {
            8: 0.9, 9: 1.0, 10: 1.0, 11: 0.95, 12: 0.9,
            13: 0.85, 14: 0.9, 15: 0.95, 16: 1.0, 17: 0.95,
            18: 0.9, 19: 0.85, 20: 0.8, 21: 0.75, 22: 0.7
        }
        
        fatigue = fatigue_factors.get(hour, 0.8)
        
        efficiency = base * fatigue + random.uniform(-5, 5)
        return max(60, min(98, efficiency))
    
    def calculate_abandon_probability(self, wait_time: float, queue_type: str) -> float:
        """
        Calcula probabilidad de abandono basada en tiempo de espera
        
        Args:
            wait_time: Tiempo de espera en segundos
            queue_type: Tipo de consulta
            
        Returns:
            Probabilidad de abandono (0-1)
        """
        # Tolerancia base por tipo de consulta
        tolerance = {
            'Técnico': 300,     # 5 minutos
            'Comercial': 180,   # 3 minutos
            'Facturación': 240, # 4 minutos
            'Reclamos': 400,    # 6.7 minutos (más tolerancia)
            'Información': 120  # 2 minutos
        }
        
        threshold = tolerance.get(queue_type, 240)
        
        if wait_time <= threshold:
            return 0.01  # Abandono mínimo
        else:
            # Probabilidad crece exponencialmente después del threshold
            excess_time = wait_time - threshold
            probability = 0.01 + (excess_time / 600) * 0.4  # Máximo 40%
            return min(0.5, probability)
    
    def generate_single_call(self, timestamp: datetime.datetime, center: str, 
                           call_id: str, hour_volume: int) -> CallMetrics:
        """
        Genera una llamada individual con todas sus métricas
        
        Args:
            timestamp: Timestamp de la llamada
            center: Centro de contacto
            call_id: ID único de la llamada
            hour_volume: Volumen total de la hora
            
        Returns:
            Objeto CallMetrics con todos los datos
        """
        # Seleccionar tipo de consulta basado en distribución
        queue_type = np.random.choice(
            list(self.queue_types.keys()),
            p=list(self.queue_types.values())
        )
        
        # Seleccionar tipo de interacción
        interaction_type = np.random.choice(
            list(self.interaction_types.keys()),
            p=list(self.interaction_types.values())
        )
        
        # Seleccionar prioridad
        priority = np.random.choice(
            list(self.priority_levels.keys()),
            p=list(self.priority_levels.values())
        )
        
        # Generar métricas dependientes
        wait_time = self.generate_wait_time(queue_type, timestamp.hour, hour_volume)
        
        # Determinar si se abandona
        abandon_prob = self.calculate_abandon_probability(wait_time, queue_type)
        abandoned = random.random() < abandon_prob
        
        if abandoned:
            # Llamada abandonada - métricas limitadas
            return CallMetrics(
                timestamp=timestamp,
                call_id=call_id,
                center=center,
                queue_type=queue_type,
                wait_time=wait_time,
                call_duration=0,
                resolved_first_call=False,
                customer_satisfaction=1.0,  # Muy insatisfecho
                agent_id="",
                agent_efficiency=0,
                abandoned=True,
                interaction_type=interaction_type,
                priority=priority
            )
        
        # Llamada atendida
        agent_efficiency = self.generate_agent_efficiency(timestamp.hour, queue_type)
        agent_id = f"AGT_{center[:3]}_{random.randint(1000, 9999)}"
        
        fcr_prob = self.calculate_fcr_probability(queue_type, agent_efficiency, priority)
        resolved_first_call = random.random() < fcr_prob
        
        call_duration = self.generate_call_duration(queue_type, resolved_first_call)
        csat_score = self.calculate_csat_score(wait_time, call_duration, 
                                             resolved_first_call, queue_type)
        
        return CallMetrics(
            timestamp=timestamp,
            call_id=call_id,
            center=center,
            queue_type=queue_type,
            wait_time=wait_time,
            call_duration=call_duration,
            resolved_first_call=resolved_first_call,
            customer_satisfaction=csat_score,
            agent_id=agent_id,
            agent_efficiency=agent_efficiency,
            abandoned=False,
            interaction_type=interaction_type,
            priority=priority
        )
    
    def generate_daily_data(self, date: datetime.date) -> List[CallMetrics]:
        """
        Genera datos completos para un día específico
        
        Args:
            date: Fecha para generar datos
            
        Returns:
            Lista de CallMetrics para el día
        """
        daily_calls = []
        call_counter = 0
        
        logger.info(f"Generando datos para {date}")
        
        for center in self.centers:
            for hour in range(8, 23):  # 8 AM a 10 PM
                hour_volume = self.generate_call_volume(date, hour, center)
                
                for call_num in range(hour_volume):
                    call_counter += 1
                    
                    # Timestamp aleatorio dentro de la hora
                    minute = random.randint(0, 59)
                    second = random.randint(0, 59)
                    timestamp = datetime.datetime.combine(
                        date, 
                        datetime.time(hour, minute, second)
                    )
                    
                    call_id = f"CALL_{date.strftime('%Y%m%d')}_{call_counter:06d}"
                    
                    call = self.generate_single_call(timestamp, center, call_id, hour_volume)
                    daily_calls.append(call)
        
        return daily_calls
    
    def calculate_daily_aggregates(self, calls: List[CallMetrics], date: datetime.date) -> Dict[str, DailyAggregates]:
        """
        Calcula métricas agregadas diarias por centro
        
        Args:
            calls: Lista de llamadas del día
            date: Fecha de las llamadas
            
        Returns:
            Diccionario con agregados por centro
        """
        aggregates = {}
        
        for center in self.centers:
            center_calls = [call for call in calls if call.center == center]
            
            if not center_calls:
                continue
                
            # Llamadas no abandonadas
            answered_calls = [call for call in center_calls if not call.abandoned]
            
            # Métricas básicas
            total_calls = len(center_calls)
            abandoned_calls = len([call for call in center_calls if call.abandoned])
            
            # Promedios
            avg_wait_time = np.mean([call.wait_time for call in center_calls])
            avg_call_duration = np.mean([call.call_duration for call in answered_calls]) if answered_calls else 0
            avg_csat = np.mean([call.customer_satisfaction for call in answered_calls]) if answered_calls else 0
            avg_efficiency = np.mean([call.agent_efficiency for call in answered_calls]) if answered_calls else 0
            
            # Tasas
            fcr_rate = np.mean([call.resolved_first_call for call in answered_calls]) * 100 if answered_calls else 0
            abandon_rate = (abandoned_calls / total_calls) * 100 if total_calls > 0 else 0
            
            # Distribución por horas pico
            peak_hours = [10, 11, 14, 15, 16]  # Horas pico
            peak_calls = [call for call in center_calls if call.timestamp.hour in peak_hours]
            peak_hour_volume = len(peak_calls)
            off_peak_volume = total_calls - peak_hour_volume
            
            # Distribución por tipo de consulta
            queue_distribution = {}
            for queue_type in self.queue_types.keys():
                queue_calls = [call for call in center_calls if call.queue_type == queue_type]
                queue_distribution[queue_type] = len(queue_calls)
            
            aggregates[center] = DailyAggregates(
                date=date,
                center=center,
                total_calls=total_calls,
                avg_wait_time=avg_wait_time,
                avg_call_duration=avg_call_duration,
                fcr_rate=fcr_rate,
                avg_csat=avg_csat,
                efficiency=avg_efficiency,
                abandon_rate=abandon_rate,
                peak_hour_volume=peak_hour_volume,
                off_peak_volume=off_peak_volume,
                queue_distribution=queue_distribution
            )
        
        return aggregates
    
    def run_simulation(self) -> None:
        """Ejecuta la simulación completa"""
        logger.info(f"Iniciando simulación de {self.days} días desde {self.start_date}")
        
        for day in range(self.days):
            current_date = self.start_date + datetime.timedelta(days=day)
            
            # Generar llamadas del día
            daily_calls = self.generate_daily_data(current_date)
            self.call_data.extend(daily_calls)
            
            # Calcular agregados diarios
            daily_agg = self.calculate_daily_aggregates(daily_calls, current_date)
            self.daily_aggregates.extend(daily_agg.values())
            
            if day % 10 == 0:
                logger.info(f"Progreso: {day}/{self.days} días completados")
        
        logger.info(f"Simulación completada. Total llamadas generadas: {len(self.call_data)}")
    
    def export_to_json(self, filename: str = None) -> None:
        """Exporta los datos a JSON"""
        if filename is None:
            filename = f"data/contact_center_data_{self.start_date}_{self.days}days.json"
        
        # Convertir a diccionarios serializables
        calls_dict = [asdict(call) for call in self.call_data]
        aggregates_dict = [asdict(agg) for agg in self.daily_aggregates]
        
        # Convertir timestamps y dates a strings
        for call in calls_dict:
            call['timestamp'] = call['timestamp'].isoformat()
        
        for agg in aggregates_dict:
            agg['date'] = agg['date'].isoformat()
        
        export_data = {
            'metadata': {
                'start_date': self.start_date.isoformat(),
                'days': self.days,
                'total_calls': len(self.call_data),
                'centers': self.centers,
                'generated_at': datetime.datetime.now().isoformat()
            },
            'calls': calls_dict,
            'daily_aggregates': aggregates_dict
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Datos exportados a {filename}")
    
    def export_to_csv(self, filename: str = None) -> None:
        """Exporta los datos a CSV"""
        if filename is None:
            filename = f"data/contact_center_calls_{self.start_date}_{self.days}days.csv"
        
        # Convertir a DataFrame
        calls_dict = [asdict(call) for call in self.call_data]
        df = pd.DataFrame(calls_dict)
        
        # Exportar
        df.to_csv(filename, index=False, encoding='utf-8')
        logger.info(f"Llamadas exportadas a {filename}")
        
        # Exportar agregados
        agg_filename = filename.replace('calls_', 'aggregates_')
        agg_dict = [asdict(agg) for agg in self.daily_aggregates]
        agg_df = pd.DataFrame(agg_dict)
        agg_df.to_csv(agg_filename, index=False, encoding='utf-8')
        logger.info(f"Agregados exportados a {agg_filename}")
    
    def generate_summary_report(self) -> Dict[str, Any]:
        """Genera reporte resumen de la simulación"""
        if not self.call_data:
            return {}
        
        total_calls = len(self.call_data)
        answered_calls = [call for call in self.call_data if not call.abandoned]
        
        summary = {
            'simulation_period': {
                'start_date': self.start_date.isoformat(),
                'end_date': (self.start_date + datetime.timedelta(days=self.days-1)).isoformat(),
                'total_days': self.days
            },
            'overall_metrics': {
                'total_calls': total_calls,
                'answered_calls': len(answered_calls),
                'abandoned_calls': total_calls - len(answered_calls),
                'avg_wait_time_seconds': np.mean([call.wait_time for call in self.call_data]),
                'avg_call_duration_seconds': np.mean([call.call_duration for call in answered_calls]) if answered_calls else 0,
                'overall_fcr_rate': np.mean([call.resolved_first_call for call in answered_calls]) * 100 if answered_calls else 0,
                'overall_csat': np.mean([call.customer_satisfaction for call in answered_calls]) if answered_calls else 0,
                'overall_efficiency': np.mean([call.agent_efficiency for call in answered_calls]) if answered_calls else 0,
                'overall_abandon_rate': ((total_calls - len(answered_calls)) / total_calls) * 100 if total_calls > 0 else 0
            },
            'by_center': {},
            'by_queue_type': {},
            'by_hour': {},
            'by_day_of_week': {}
        }
        
        # Métricas por centro
        for center in self.centers:
            center_calls = [call for call in self.call_data if call.center == center]
            if center_calls:
                center_answered = [call for call in center_calls if not call.abandoned]
                summary['by_center'][center] = {
                    'total_calls': len(center_calls),
                    'avg_wait_time': np.mean([call.wait_time for call in center_calls]),
                    'fcr_rate': np.mean([call.resolved_first_call for call in center_answered]) * 100 if center_answered else 0,
                    'avg_csat': np.mean([call.customer_satisfaction for call in center_answered]) if center_answered else 0
                }
        
        # Métricas por tipo de consulta
        for queue_type in self.queue_types.keys():
            queue_calls = [call for call in answered_calls if call.queue_type == queue_type]
            if queue_calls:
                summary['by_queue_type'][queue_type] = {
                    'total_calls': len(queue_calls),
                    'avg_duration': np.mean([call.call_duration for call in queue_calls]),
                    'fcr_rate': np.mean([call.resolved_first_call for call in queue_calls]) * 100,
                    'avg_csat': np.mean([call.customer_satisfaction for call in queue_calls])
                }
        
        return summary
    
    def validate_data(self) -> Dict[str, bool]:
        """Valida la calidad de los datos generados"""
        validations = {}
        
        if not self.call_data:
            validations['has_data'] = False
            return validations
        
        validations['has_data'] = True
        
        # Validar rangos de métricas
        wait_times = [call.wait_time for call in self.call_data]
        validations['wait_times_in_range'] = all(0 <= wt <= 3600 for wt in wait_times)  # Máximo 1 hora
        
        answered_calls = [call for call in self.call_data if not call.abandoned]
        if answered_calls:
            durations = [call.call_duration for call in answered_calls]
            validations['durations_in_range'] = all(60 <= d <= 7200 for d in durations)  # 1 min a 2 horas
            
            csat_scores = [call.customer_satisfaction for call in answered_calls]
            validations['csat_in_range'] = all(1.0 <= score <= 5.0 for score in csat_scores)
            
            efficiencies = [call.agent_efficiency for call in answered_calls]
            validations['efficiency_in_range'] = all(0 <= eff <= 100 for eff in efficiencies)
        
        # Validar distribuciones
        queue_counts = {}
        for call in self.call_data:
            queue_counts[call.queue_type] = queue_counts.get(call.queue_type, 0) + 1
        
        total_calls = len(self.call_data)
        for queue_type, expected_pct in self.queue_types.items():
            actual_pct = queue_counts.get(queue_type, 0) / total_calls
            # Permitir ±5% de variación
            validations[f'{queue_type}_distribution_ok'] = abs(actual_pct - expected_pct) <= 0.05
        
        # Validar correlaciones esperadas
        if answered_calls:
            # Correlación negativa entre tiempo de espera y CSAT
            wait_times_answered = [call.wait_time for call in answered_calls]
            csat_scores_answered = [call.customer_satisfaction for call in answered_calls]
            correlation = np.corrcoef(wait_times_answered, csat_scores_answered)[0, 1]
            validations['wait_time_csat_correlation'] = correlation < -0.1
        
        return validations

def create_scenarios(simulator: ContactCenterSimulator) -> Dict[str, ContactCenterSimulator]:
    """Crea diferentes escenarios de simulación"""
    scenarios = {}
    
    # Escenario 1: Pico de demanda inesperado
    peak_simulator = ContactCenterSimulator(days=7)
    # Multiplicar volúmenes por 1.5 en horas pico
    original_patterns = peak_simulator.hourly_patterns.copy()
    for hour in [10, 11, 14, 15, 16]:
        peak_simulator.hourly_patterns[hour] *= 1.5
    scenarios['peak_demand'] = peak_simulator
    
    # Escenario 2: Escasez de personal
    staff_simulator = ContactCenterSimulator(days=7)
    # Reducir eficiencia y aumentar tiempos de espera
    original_efficiency = staff_simulator.generate_agent_efficiency
    def reduced_efficiency(hour, queue_type):
        return original_efficiency(hour, queue_type) * 0.8
    staff_simulator.generate_agent_efficiency = reduced_efficiency
    scenarios['staff_shortage'] = staff_simulator
    
    # Escenario 3: Caída del sistema
    outage_simulator = ContactCenterSimulator(days=1)
    # Simular 2 horas de caída (incrementar significativamente tiempos)
    original_wait = outage_simulator.generate_wait_time
    def outage_wait_time(queue_type, hour, call_volume):
        if 14 <= hour <= 16:  # 2-4 PM caída
            return original_wait(queue_type, hour, call_volume) * 3
        return original_wait(queue_type, hour, call_volume)
    outage_simulator.generate_wait_time = outage_wait_time
    scenarios['system_outage'] = outage_simulator
    
    return scenarios

def main():
    """Función principal del simulador"""
    parser = argparse.ArgumentParser(description='Contact Center Data Simulator')
    parser.add_argument('--days', type=int, default=90, help='Días a simular')
    parser.add_argument('--start-date', type=str, help='Fecha de inicio (YYYY-MM-DD)')
    parser.add_argument('--export-format', choices=['json', 'csv', 'both'], default='both')
    parser.add_argument('--validate', action='store_true', help='Validar datos generados')
    parser.add_argument('--scenarios', action='store_true', help='Generar escenarios adicionales')
    parser.add_argument('--output-dir', default='data', help='Directorio de salida')
    
    args = parser.parse_args()
    
    # Crear directorio de salida
    import os
    os.makedirs(args.output_dir, exist_ok=True)
    os.makedirs('logs', exist_ok=True)
    
    # Parsear fecha de inicio
    start_date = None
    if args.start_date:
        start_date = datetime.datetime.strptime(args.start_date, '%Y-%m-%d').date()
    
    # Crear y ejecutar simulador principal
    simulator = ContactCenterSimulator(start_date=start_date, days=args.days)
    simulator.run_simulation()
    
    # Exportar datos
    if args.export_format in ['json', 'both']:
        simulator.export_to_json(f"{args.output_dir}/contact_center_data.json")
    
    if args.export_format in ['csv', 'both']:
        simulator.export_to_csv(f"{args.output_dir}/contact_center_calls.csv")
    
    # Generar y exportar reporte resumen
    summary = simulator.generate_summary_report()
    with open(f"{args.output_dir}/simulation_summary.json", 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    # Validar datos si se solicita
    if args.validate:
        validations = simulator.validate_data()
        print("\n=== VALIDACIÓN DE DATOS ===")
        for validation, passed in validations.items():
            status = "✅ PASS" if passed else "❌ FAIL"
            print(f"{validation}: {status}")
        
        # Exportar validaciones
        with open(f"{args.output_dir}/validation_results.json", 'w') as f:
            json.dump(validations, f, indent=2)
    
    # Generar escenarios adicionales si se solicita
    if args.scenarios:
        print("\n=== GENERANDO ESCENARIOS ===")
        scenarios = create_scenarios(simulator)
        
        for scenario_name, scenario_sim in scenarios.items():
            print(f"Generando escenario: {scenario_name}")
            scenario_sim.run_simulation()
            
            # Exportar escenario
            scenario_sim.export_to_json(f"{args.output_dir}/scenario_{scenario_name}.json")
            
            # Reporte del escenario
            scenario_summary = scenario_sim.generate_summary_report()
            with open(f"{args.output_dir}/scenario_{scenario_name}_summary.json", 'w') as f:
                json.dump(scenario_summary, f, indent=2, ensure_ascii=False)
    
    print(f"\n✅ Simulación completada exitosamente!")
    print(f"📁 Archivos generados en: {args.output_dir}/")
    print(f"📊 Total de llamadas simuladas: {len(simulator.call_data):,}")
    print(f"📈 Resumen disponible en: {args.output_dir}/simulation_summary.json")

if __name__ == "__main__":
    main()