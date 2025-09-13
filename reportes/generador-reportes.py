#!/usr/bin/env python3
"""
Generador Automático de Reportes - Contact Center BPI
====================================================

Sistema completo de generación automática de reportes para Contact Center
con capacidades de análisis, visualización y distribución automatizada.

Desarrollado para el proyecto BPI Emergia.

Autor: Consultor BPI Senior
Fecha: Septiembre 2024
"""

import os
import json
import datetime
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from jinja2 import Template, Environment, FileSystemLoader
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.charts.barcharts import VerticalBarChart
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import plotly.offline as pyo
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import argparse
import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import base64
from io import BytesIO

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/reports.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuración de estilo para gráficos
plt.style.use('seaborn-v0_8')
sns.set_palette("husl")

@dataclass
class ReportConfig:
    """Configuración para generación de reportes"""
    report_type: str
    output_format: str
    period_start: datetime.date
    period_end: datetime.date
    centers: List[str]
    metrics: List[str]
    recipients: List[str]
    template_path: str
    output_path: str
    include_charts: bool = True
    include_recommendations: bool = True
    auto_send: bool = False

class ContactCenterReportGenerator:
    """Generador principal de reportes de Contact Center"""
    
    def __init__(self, data_path: str = "data/contact_center_data.json"):
        """
        Inicializa el generador de reportes
        
        Args:
            data_path: Ruta al archivo de datos del Contact Center
        """
        self.data_path = data_path
        self.data = None
        self.processed_data = {}
        self.charts = {}
        self.templates_dir = "reportes/templates"
        self.output_dir = "reportes/output"
        
        # Crear directorios si no existen
        os.makedirs(self.templates_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs("logs", exist_ok=True)
        
        # Configuración de email
        self.smtp_config = {
            'server': 'smtp.gmail.com',
            'port': 587,
            'username': '',  # Configurar según necesidad
            'password': '',  # Configurar según necesidad
        }
        
        logger.info("Generador de reportes inicializado")
    
    def load_data(self) -> bool:
        """
        Carga los datos del Contact Center desde archivo JSON
        
        Returns:
            True si la carga fue exitosa, False en caso contrario
        """
        try:
            with open(self.data_path, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            
            logger.info(f"Datos cargados exitosamente desde {self.data_path}")
            return True
            
        except FileNotFoundError:
            logger.error(f"Archivo de datos no encontrado: {self.data_path}")
            return False
        except json.JSONDecodeError:
            logger.error("Error al decodificar JSON")
            return False
        except Exception as e:
            logger.error(f"Error inesperado al cargar datos: {e}")
            return False
    
    def process_data(self, config: ReportConfig) -> Dict[str, Any]:
        """
        Procesa los datos según la configuración del reporte
        
        Args:
            config: Configuración del reporte
            
        Returns:
            Datos procesados para el reporte
        """
        if not self.data:
            logger.error("No hay datos cargados")
            return {}
        
        # Convertir datos a DataFrame
        calls_df = pd.DataFrame(self.data['calls'])
        calls_df['timestamp'] = pd.to_datetime(calls_df['timestamp'])
        calls_df['date'] = calls_df['timestamp'].dt.date
        
        # Filtrar por período
        mask = (calls_df['date'] >= config.period_start) & (calls_df['date'] <= config.period_end)
        filtered_calls = calls_df[mask]
        
        # Filtrar por centros si se especifica
        if config.centers and 'all' not in config.centers:
            filtered_calls = filtered_calls[filtered_calls['center'].isin(config.centers)]
        
        # Calcular métricas agregadas
        processed = {
            'period': {
                'start': config.period_start.strftime('%Y-%m-%d'),
                'end': config.period_end.strftime('%Y-%m-%d'),
                'days': (config.period_end - config.period_start).days + 1
            },
            'summary': self._calculate_summary_metrics(filtered_calls),
            'daily_trends': self._calculate_daily_trends(filtered_calls),
            'hourly_patterns': self._calculate_hourly_patterns(filtered_calls),
            'center_performance': self._calculate_center_performance(filtered_calls),
            'queue_analysis': self._calculate_queue_analysis(filtered_calls),
            'agent_performance': self._calculate_agent_performance(filtered_calls),
            'recommendations': self._generate_recommendations(filtered_calls)
        }
        
        self.processed_data = processed
        logger.info("Datos procesados exitosamente")
        return processed
    
    def _calculate_summary_metrics(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Calcula métricas resumen del período"""
        answered_calls = df[~df['abandoned']]
        
        return {
            'total_calls': len(df),
            'answered_calls': len(answered_calls),
            'abandoned_calls': len(df[df['abandoned']]),
            'abandon_rate': (len(df[df['abandoned']]) / len(df) * 100) if len(df) > 0 else 0,
            'avg_wait_time': df['wait_time'].mean(),
            'avg_call_duration': answered_calls['call_duration'].mean() if len(answered_calls) > 0 else 0,
            'fcr_rate': (answered_calls['resolved_first_call'].sum() / len(answered_calls) * 100) if len(answered_calls) > 0 else 0,
            'avg_csat': answered_calls['customer_satisfaction'].mean() if len(answered_calls) > 0 else 0,
            'avg_agent_efficiency': answered_calls['agent_efficiency'].mean() if len(answered_calls) > 0 else 0,
            'peak_hour_calls': df.groupby(df['timestamp'].dt.hour)['timestamp'].count().max(),
            'busiest_day': df.groupby(df['date'])['timestamp'].count().idxmax() if len(df) > 0 else None
        }
    
    def _calculate_daily_trends(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Calcula tendencias diarias"""
        daily_stats = df.groupby(df['date']).agg({
            'timestamp': 'count',
            'wait_time': 'mean',
            'call_duration': 'mean',
            'customer_satisfaction': 'mean',
            'abandoned': lambda x: (x == True).sum()
        }).rename(columns={
            'timestamp': 'call_count',
            'wait_time': 'avg_wait_time',
            'call_duration': 'avg_duration',
            'customer_satisfaction': 'avg_csat',
            'abandoned': 'abandoned_count'
        })
        
        daily_stats['abandon_rate'] = (daily_stats['abandoned_count'] / daily_stats['call_count'] * 100)
        
        return {
            'dates': daily_stats.index.astype(str).tolist(),
            'call_volumes': daily_stats['call_count'].tolist(),
            'wait_times': daily_stats['avg_wait_time'].tolist(),
            'csat_scores': daily_stats['avg_csat'].tolist(),
            'abandon_rates': daily_stats['abandon_rate'].tolist()
        }
    
    def _calculate_hourly_patterns(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Calcula patrones por hora del día"""
        hourly_stats = df.groupby(df['timestamp'].dt.hour).agg({
            'timestamp': 'count',
            'wait_time': 'mean',
            'abandoned': lambda x: (x == True).sum()
        }).rename(columns={
            'timestamp': 'call_count',
            'wait_time': 'avg_wait_time',
            'abandoned': 'abandoned_count'
        })
        
        return {
            'hours': hourly_stats.index.tolist(),
            'call_volumes': hourly_stats['call_count'].tolist(),
            'wait_times': hourly_stats['avg_wait_time'].tolist(),
            'abandon_rates': (hourly_stats['abandoned_count'] / hourly_stats['call_count'] * 100).tolist()
        }
    
    def _calculate_center_performance(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Calcula performance por centro"""
        answered_calls = df[~df['abandoned']]
        
        center_stats = df.groupby('center').agg({
            'timestamp': 'count',
            'wait_time': 'mean',
            'abandoned': lambda x: (x == True).sum()
        }).rename(columns={
            'timestamp': 'total_calls',
            'wait_time': 'avg_wait_time',
            'abandoned': 'abandoned_calls'
        })
        
        # Calcular métricas adicionales para llamadas contestadas
        answered_stats = answered_calls.groupby('center').agg({
            'call_duration': 'mean',
            'customer_satisfaction': 'mean',
            'agent_efficiency': 'mean',
            'resolved_first_call': lambda x: (x == True).sum() / len(x) * 100
        }).rename(columns={
            'call_duration': 'avg_duration',
            'customer_satisfaction': 'avg_csat',
            'agent_efficiency': 'avg_efficiency',
            'resolved_first_call': 'fcr_rate'
        })
        
        # Combinar estadísticas
        combined_stats = center_stats.join(answered_stats, how='left')
        combined_stats['abandon_rate'] = (combined_stats['abandoned_calls'] / combined_stats['total_calls'] * 100)
        
        return {
            'centers': combined_stats.index.tolist(),
            'performance_data': combined_stats.fillna(0).to_dict('records')
        }
    
    def _calculate_queue_analysis(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analiza performance por tipo de consulta"""
        answered_calls = df[~df['abandoned']]
        
        queue_stats = answered_calls.groupby('queue_type').agg({
            'timestamp': 'count',
            'wait_time': 'mean',
            'call_duration': 'mean',
            'customer_satisfaction': 'mean',
            'resolved_first_call': lambda x: (x == True).sum() / len(x) * 100
        }).rename(columns={
            'timestamp': 'call_count',
            'wait_time': 'avg_wait_time',
            'call_duration': 'avg_duration',
            'customer_satisfaction': 'avg_csat',
            'resolved_first_call': 'fcr_rate'
        })
        
        # Calcular distribución
        total_calls = len(answered_calls)
        queue_stats['percentage'] = (queue_stats['call_count'] / total_calls * 100)
        
        return {
            'queue_types': queue_stats.index.tolist(),
            'distribution': queue_stats['percentage'].tolist(),
            'performance_data': queue_stats.to_dict('records')
        }
    
    def _calculate_agent_performance(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analiza performance de agentes"""
        answered_calls = df[~df['abandoned']]
        
        if len(answered_calls) == 0:
            return {'top_performers': [], 'improvement_needed': []}
        
        agent_stats = answered_calls.groupby('agent_id').agg({
            'timestamp': 'count',
            'call_duration': 'mean',
            'customer_satisfaction': 'mean',
            'agent_efficiency': 'mean',
            'resolved_first_call': lambda x: (x == True).sum() / len(x) * 100
        }).rename(columns={
            'timestamp': 'call_count',
            'call_duration': 'avg_duration',
            'customer_satisfaction': 'avg_csat',
            'agent_efficiency': 'avg_efficiency',
            'resolved_first_call': 'fcr_rate'
        })
        
        # Filtrar agentes con al menos 10 llamadas
        agent_stats = agent_stats[agent_stats['call_count'] >= 10]
        
        if len(agent_stats) == 0:
            return {'top_performers': [], 'improvement_needed': []}
        
        # Calcular score compuesto
        agent_stats['composite_score'] = (
            agent_stats['avg_csat'] * 0.3 +
            agent_stats['fcr_rate'] * 0.003 +  # Normalizar a escala 0-1
            agent_stats['avg_efficiency'] * 0.01 * 0.3 +  # Normalizar a escala 0-1
            (1 / (agent_stats['avg_duration'] / 300)) * 0.4  # Eficiencia de tiempo
        )
        
        # Top 5 y bottom 5
        top_performers = agent_stats.nlargest(5, 'composite_score').to_dict('records')
        improvement_needed = agent_stats.nsmallest(5, 'composite_score').to_dict('records')
        
        return {
            'top_performers': [dict(agent_id=idx, **data) for idx, data in 
                             zip(agent_stats.nlargest(5, 'composite_score').index, top_performers)],
            'improvement_needed': [dict(agent_id=idx, **data) for idx, data in 
                                 zip(agent_stats.nsmallest(5, 'composite_score').index, improvement_needed)]
        }
    
    def _generate_recommendations(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Genera recomendaciones basadas en los datos"""
        recommendations = []
        
        # Analizar métricas clave
        abandon_rate = len(df[df['abandoned']]) / len(df) * 100 if len(df) > 0 else 0
        avg_wait_time = df['wait_time'].mean()
        answered_calls = df[~df['abandoned']]
        fcr_rate = (answered_calls['resolved_first_call'].sum() / len(answered_calls) * 100) if len(answered_calls) > 0 else 0
        avg_csat = answered_calls['customer_satisfaction'].mean() if len(answered_calls) > 0 else 0
        
        # Recomendación 1: Tasa de abandono alta
        if abandon_rate > 8:
            recommendations.append({
                'priority': 'Alta',
                'category': 'Operaciones',
                'title': 'Reducir Tasa de Abandono',
                'description': f'La tasa de abandono actual ({abandon_rate:.1f}%) supera el objetivo del 8%.',
                'actions': [
                    'Implementar callback automático para llamadas en espera > 3 minutos',
                    'Optimizar staffing en horas pico',
                    'Mejorar predicción de demanda con analytics'
                ],
                'expected_impact': 'Reducción del 30-40% en tasa de abandono',
                'timeline': '30-45 días',
                'investment': '$15,000'
            })
        
        # Recomendación 2: Tiempo de espera alto
        if avg_wait_time > 180:  # 3 minutos
            recommendations.append({
                'priority': 'Alta',
                'category': 'Eficiencia',
                'title': 'Optimizar Tiempo de Espera',
                'description': f'El tiempo promedio de espera ({avg_wait_time/60:.1f} min) supera el objetivo de 3 minutos.',
                'actions': [
                    'Implementar intelligent routing basado en skills',
                    'Crear IVR con self-service para consultas simples',
                    'Balancear carga entre centros en tiempo real'
                ],
                'expected_impact': 'Reducción del 25-35% en tiempo de espera',
                'timeline': '45-60 días',
                'investment': '$25,000'
            })
        
        # Recomendación 3: FCR bajo
        if fcr_rate < 80:
            recommendations.append({
                'priority': 'Media',
                'category': 'Calidad',
                'title': 'Mejorar Resolución en Primera Llamada',
                'description': f'FCR actual ({fcr_rate:.1f}%) por debajo del objetivo del 85%.',
                'actions': [
                    'Implementar knowledge base con AI search',
                    'Expandir autoridad de resolución de agentes',
                    'Crear scripts inteligentes por tipo de consulta'
                ],
                'expected_impact': 'Aumento del 15-20% en FCR',
                'timeline': '60-90 días',
                'investment': '$20,000'
            })
        
        # Recomendación 4: CSAT bajo
        if avg_csat < 4.0:
            recommendations.append({
                'priority': 'Media',
                'category': 'Experiencia Cliente',
                'title': 'Incrementar Satisfacción del Cliente',
                'description': f'CSAT promedio ({avg_csat:.1f}/5) por debajo del objetivo de 4.0.',
                'actions': [
                    'Programa de soft skills training para agentes',
                    'Implementar real-time coaching alerts',
                    'Sistema de follow-up post-llamada automatizado'
                ],
                'expected_impact': 'Aumento del 10-15% en CSAT',
                'timeline': '90-120 días',
                'investment': '$18,000'
            })
        
        # Recomendación 5: Automatización RPA
        recommendations.append({
            'priority': 'Media',
            'category': 'Automatización',
            'title': 'Implementar RPA para Tareas Administrativas',
            'description': 'Automatizar procesos repetitivos para liberar tiempo de agentes.',
            'actions': [
                'Automatizar actualización de datos de cliente',
                'RPA para generación de reportes diarios',
                'Auto-documentación de llamadas con IA'
            ],
            'expected_impact': 'Liberación de 45 min/día por agente',
            'timeline': '90-120 días',
            'investment': '$35,000'
        })
        
        return recommendations
    
    def generate_charts(self, data: Dict[str, Any]) -> Dict[str, str]:
        """
        Genera gráficos para el reporte
        
        Args:
            data: Datos procesados del reporte
            
        Returns:
            Diccionario con paths de las imágenes generadas
        """
        charts = {}
        
        # Configuración de estilo
        plt.rcParams['figure.figsize'] = (12, 8)
        plt.rcParams['font.size'] = 10
        
        # Gráfico 1: Tendencia diaria de llamadas
        fig, ax = plt.subplots(figsize=(12, 6))
        dates = [datetime.datetime.strptime(d, '%Y-%m-%d').strftime('%m-%d') for d in data['daily_trends']['dates']]
        ax.plot(dates, data['daily_trends']['call_volumes'], marker='o', linewidth=2, markersize=6)
        ax.set_title('Volumen Diario de Llamadas', fontsize=14, fontweight='bold')
        ax.set_xlabel('Fecha')
        ax.set_ylabel('Número de Llamadas')
        ax.grid(True, alpha=0.3)
        plt.xticks(rotation=45)
        plt.tight_layout()
        
        chart_path = os.path.join(self.output_dir, 'daily_volume_trend.png')
        plt.savefig(chart_path, dpi=300, bbox_inches='tight')
        charts['daily_volume'] = chart_path
        plt.close()
        
        # Gráfico 2: Performance por centro
        if data['center_performance']['centers']:
            fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(14, 10))
            
            centers = data['center_performance']['centers']
            perf_data = data['center_performance']['performance_data']
            
            # Abandon rate por centro
            abandon_rates = [d.get('abandon_rate', 0) for d in perf_data]
            ax1.bar(centers, abandon_rates, color='lightcoral')
            ax1.set_title('Tasa de Abandono por Centro')
            ax1.set_ylabel('Tasa de Abandono (%)')
            ax1.tick_params(axis='x', rotation=45)
            
            # CSAT por centro
            csat_scores = [d.get('avg_csat', 0) for d in perf_data]
            ax2.bar(centers, csat_scores, color='lightgreen')
            ax2.set_title('CSAT Promedio por Centro')
            ax2.set_ylabel('CSAT Score')
            ax2.set_ylim(0, 5)
            ax2.tick_params(axis='x', rotation=45)
            
            # FCR por centro
            fcr_rates = [d.get('fcr_rate', 0) for d in perf_data]
            ax3.bar(centers, fcr_rates, color='lightblue')
            ax3.set_title('FCR por Centro')
            ax3.set_ylabel('FCR (%)')
            ax3.tick_params(axis='x', rotation=45)
            
            # Efficiency por centro
            efficiency_scores = [d.get('avg_efficiency', 0) for d in perf_data]
            ax4.bar(centers, efficiency_scores, color='lightsalmon')
            ax4.set_title('Eficiencia Promedio por Centro')
            ax4.set_ylabel('Eficiencia (%)')
            ax4.tick_params(axis='x', rotation=45)
            
            plt.tight_layout()
            chart_path = os.path.join(self.output_dir, 'center_performance.png')
            plt.savefig(chart_path, dpi=300, bbox_inches='tight')
            charts['center_performance'] = chart_path
            plt.close()
        
        # Gráfico 3: Distribución por tipo de consulta
        if data['queue_analysis']['queue_types']:
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
            
            queue_types = data['queue_analysis']['queue_types']
            distribution = data['queue_analysis']['distribution']
            
            # Pie chart de distribución
            ax1.pie(distribution, labels=queue_types, autopct='%1.1f%%', startangle=90)
            ax1.set_title('Distribución de Consultas por Tipo')
            
            # Bar chart de FCR por tipo
            queue_data = data['queue_analysis']['performance_data']
            fcr_by_queue = [d.get('fcr_rate', 0) for d in queue_data]
            ax2.bar(queue_types, fcr_by_queue, color='skyblue')
            ax2.set_title('FCR por Tipo de Consulta')
            ax2.set_ylabel('FCR (%)')
            ax2.tick_params(axis='x', rotation=45)
            
            plt.tight_layout()
            chart_path = os.path.join(self.output_dir, 'queue_analysis.png')
            plt.savefig(chart_path, dpi=300, bbox_inches='tight')
            charts['queue_analysis'] = chart_path
            plt.close()
        
        # Gráfico 4: Patrón horario
        fig, ax = plt.subplots(figsize=(12, 6))
        hours = data['hourly_patterns']['hours']
        volumes = data['hourly_patterns']['call_volumes']
        
        ax.bar(hours, volumes, color='lightsteelblue', alpha=0.7)
        ax.set_title('Patrón de Volumen por Hora del Día')
        ax.set_xlabel('Hora del Día')
        ax.set_ylabel('Número de Llamadas')
        ax.set_xticks(range(0, 24, 2))
        ax.grid(True, alpha=0.3)
        
        chart_path = os.path.join(self.output_dir, 'hourly_pattern.png')
        plt.savefig(chart_path, dpi=300, bbox_inches='tight')
        charts['hourly_pattern'] = chart_path
        plt.close()
        
        self.charts = charts
        logger.info(f"Generados {len(charts)} gráficos")
        return charts
    
    def generate_html_report(self, config: ReportConfig, data: Dict[str, Any], charts: Dict[str, str]) -> str:
        """
        Genera reporte en formato HTML
        
        Args:
            config: Configuración del reporte
            data: Datos procesados
            charts: Paths de gráficos generados
            
        Returns:
            Path del archivo HTML generado
        """
        # Template HTML
        html_template = """
        <!DOCTYPE html>
        <html lang="es">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>{{ report_title }}</title>
            <style>
                body {
                    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                    margin: 0;
                    padding: 20px;
                    background-color: #f5f5f5;
                    color: #333;
                }
                .container {
                    max-width: 1200px;
                    margin: 0 auto;
                    background-color: white;
                    padding: 30px;
                    border-radius: 10px;
                    box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                }
                .header {
                    text-align: center;
                    margin-bottom: 30px;
                    border-bottom: 3px solid #667eea;
                    padding-bottom: 20px;
                }
                .header h1 {
                    color: #667eea;
                    margin: 0;
                    font-size: 2.5em;
                }
                .header .period {
                    color: #666;
                    font-size: 1.2em;
                    margin-top: 10px;
                }
                .metrics-grid {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                    gap: 20px;
                    margin-bottom: 30px;
                }
                .metric-card {
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    color: white;
                    padding: 20px;
                    border-radius: 10px;
                    text-align: center;
                }
                .metric-value {
                    font-size: 2em;
                    font-weight: bold;
                    margin: 10px 0;
                }
                .metric-label {
                    font-size: 0.9em;
                    opacity: 0.9;
                }
                .section {
                    margin-bottom: 40px;
                }
                .section h2 {
                    color: #667eea;
                    border-bottom: 2px solid #667eea;
                    padding-bottom: 10px;
                    margin-bottom: 20px;
                }
                .chart-container {
                    text-align: center;
                    margin: 20px 0;
                }
                .chart-container img {
                    max-width: 100%;
                    height: auto;
                    border-radius: 8px;
                    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                }
                .recommendations {
                    background-color: #f8f9fa;
                    padding: 20px;
                    border-radius: 8px;
                    border-left: 4px solid #28a745;
                }
                .recommendation {
                    background-color: white;
                    margin: 15px 0;
                    padding: 15px;
                    border-radius: 5px;
                    border-left: 3px solid #667eea;
                }
                .recommendation h4 {
                    margin: 0 0 10px 0;
                    color: #667eea;
                }
                .priority-high { border-left-color: #dc3545; }
                .priority-medium { border-left-color: #ffc107; }
                .priority-low { border-left-color: #28a745; }
                .footer {
                    text-align: center;
                    margin-top: 40px;
                    padding-top: 20px;
                    border-top: 1px solid #ddd;
                    color: #666;
                }
                table {
                    width: 100%;
                    border-collapse: collapse;
                    margin: 20px 0;
                }
                th, td {
                    border: 1px solid #ddd;
                    padding: 12px;
                    text-align: left;
                }
                th {
                    background-color: #667eea;
                    color: white;
                }
                tr:nth-child(even) {
                    background-color: #f9f9f9;
                }
                .status-good { color: #28a745; font-weight: bold; }
                .status-warning { color: #ffc107; font-weight: bold; }
                .status-danger { color: #dc3545; font-weight: bold; }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>{{ report_title }}</h1>
                    <div class="period">
                        Período: {{ period_start }} - {{ period_end }}
                    </div>
                    <div class="period">
                        Generado: {{ generation_date }}
                    </div>
                </div>
                
                <div class="section">
                    <h2>📊 Resumen Ejecutivo</h2>
                    <div class="metrics-grid">
                        <div class="metric-card">
                            <div class="metric-label">Total Llamadas</div>
                            <div class="metric-value">{{ summary.total_calls|number_format }}</div>
                        </div>
                        <div class="metric-card">
                            <div class="metric-label">Tasa Abandono</div>
                            <div class="metric-value">{{ "%.1f"|format(summary.abandon_rate) }}%</div>
                        </div>
                        <div class="metric-card">
                            <div class="metric-label">Tiempo Espera Prom.</div>
                            <div class="metric-value">{{ "%.1f"|format(summary.avg_wait_time/60) }} min</div>
                        </div>
                        <div class="metric-card">
                            <div class="metric-label">FCR</div>
                            <div class="metric-value">{{ "%.1f"|format(summary.fcr_rate) }}%</div>
                        </div>
                        <div class="metric-card">
                            <div class="metric-label">CSAT</div>
                            <div class="metric-value">{{ "%.1f"|format(summary.avg_csat) }}/5</div>
                        </div>
                        <div class="metric-card">
                            <div class="metric-label">Eficiencia</div>
                            <div class="metric-value">{{ "%.1f"|format(summary.avg_agent_efficiency) }}%</div>
                        </div>
                    </div>
                </div>
                
                {% if charts.daily_volume %}
                <div class="section">
                    <h2>📈 Tendencias Diarias</h2>
                    <div class="chart-container">
                        <img src="{{ charts.daily_volume }}" alt="Volumen Diario de Llamadas">
                    </div>
                </div>
                {% endif %}
                
                {% if charts.center_performance %}
                <div class="section">
                    <h2>🏢 Performance por Centro</h2>
                    <div class="chart-container">
                        <img src="{{ charts.center_performance }}" alt="Performance por Centro">
                    </div>
                </div>
                {% endif %}
                
                {% if charts.queue_analysis %}
                <div class="section">
                    <h2>📋 Análisis por Tipo de Consulta</h2>
                    <div class="chart-container">
                        <img src="{{ charts.queue_analysis }}" alt="Análisis por Tipo de Consulta">
                    </div>
                </div>
                {% endif %}
                
                {% if charts.hourly_pattern %}
                <div class="section">
                    <h2>🕐 Patrón Horario</h2>
                    <div class="chart-container">
                        <img src="{{ charts.hourly_pattern }}" alt="Patrón Horario">
                    </div>
                </div>
                {% endif %}
                
                {% if agent_performance.top_performers %}
                <div class="section">
                    <h2>🏆 Top Performers</h2>
                    <table>
                        <thead>
                            <tr>
                                <th>Agente</th>
                                <th>Llamadas</th>
                                <th>CSAT</th>
                                <th>FCR (%)</th>
                                <th>Eficiencia (%)</th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for agent in agent_performance.top_performers[:5] %}
                            <tr>
                                <td>{{ agent.agent_id }}</td>
                                <td>{{ agent.call_count }}</td>
                                <td class="status-good">{{ "%.1f"|format(agent.avg_csat) }}</td>
                                <td class="status-good">{{ "%.1f"|format(agent.fcr_rate) }}</td>
                                <td class="status-good">{{ "%.1f"|format(agent.avg_efficiency) }}</td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
                {% endif %}
                
                {% if recommendations %}
                <div class="section">
                    <h2>💡 Recomendaciones BPI</h2>
                    <div class="recommendations">
                        {% for rec in recommendations %}
                        <div class="recommendation priority-{{ rec.priority.lower() }}">
                            <h4>{{ rec.title }} ({{ rec.priority }})</h4>
                            <p>{{ rec.description }}</p>
                            <p><strong>Impacto Esperado:</strong> {{ rec.expected_impact }}</p>
                            <p><strong>Timeline:</strong> {{ rec.timeline }} | <strong>Inversión:</strong> {{ rec.investment }}</p>
                            <ul>
                                {% for action in rec.actions %}
                                <li>{{ action }}</li>
                                {% endfor %}
                            </ul>
                        </div>
                        {% endfor %}
                    </div>
                </div>
                {% endif %}
                
                <div class="footer">
                    <p>Reporte generado por Sistema BPI Contact Center</p>
                    <p>© 2024 Emergia - Consultor BPI Senior</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        # Configurar Jinja2
        template = Template(html_template)
        
        # Determinar título del reporte
        report_titles = {
            'semanal': 'Reporte Semanal Contact Center',
            'mensual': 'Reporte Mensual Contact Center',
            'ejecutivo': 'Dashboard Ejecutivo Contact Center',
            'operacional': 'Reporte Operacional Contact Center',
            'calidad': 'Reporte de Calidad Contact Center'
        }
        
        title = report_titles.get(config.report_type, 'Reporte Contact Center')
        
        # Convertir paths de imágenes a base64 para embebido
        embedded_charts = {}
        for chart_name, chart_path in charts.items():
            if os.path.exists(chart_path):
                with open(chart_path, 'rb') as f:
                    chart_data = base64.b64encode(f.read()).decode()
                    embedded_charts[chart_name] = f"data:image/png;base64,{chart_data}"
        
        # Renderizar template
        html_content = template.render(
            report_title=title,
            period_start=config.period_start.strftime('%d/%m/%Y'),
            period_end=config.period_end.strftime('%d/%m/%Y'),
            generation_date=datetime.datetime.now().strftime('%d/%m/%Y %H:%M'),
            summary=data['summary'],
            daily_trends=data['daily_trends'],
            center_performance=data['center_performance'],
            queue_analysis=data['queue_analysis'],
            agent_performance=data['agent_performance'],
            recommendations=data['recommendations'],
            charts=embedded_charts,
            number_format=lambda x: f"{x:,}"
        )
        
        # Guardar archivo HTML
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"reporte_{config.report_type}_{timestamp}.html"
        output_path = os.path.join(self.output_dir, filename)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        logger.info(f"Reporte HTML generado: {output_path}")
        return output_path
    
    def generate_pdf_report(self, config: ReportConfig, data: Dict[str, Any]) -> str:
        """
        Genera reporte en formato PDF
        
        Args:
            config: Configuración del reporte
            data: Datos procesados
            
        Returns:
            Path del archivo PDF generado
        """
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"reporte_{config.report_type}_{timestamp}.pdf"
        output_path = os.path.join(self.output_dir, filename)
        
        # Crear documento PDF
        doc = SimpleDocTemplate(output_path, pagesize=A4)
        story = []
        styles = getSampleStyleSheet()
        
        # Estilo personalizado para títulos
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            spaceAfter=30,
            textColor=colors.HexColor('#667eea'),
            alignment=1  # Centrado
        )
        
        # Título del reporte
        title = f"Reporte Contact Center - {config.report_type.title()}"
        story.append(Paragraph(title, title_style))
        story.append(Spacer(1, 20))
        
        # Información del período
        period_info = f"Período: {config.period_start.strftime('%d/%m/%Y')} - {config.period_end.strftime('%d/%m/%Y')}"
        story.append(Paragraph(period_info, styles['Normal']))
        story.append(Spacer(1, 30))
        
        # Resumen ejecutivo
        story.append(Paragraph("Resumen Ejecutivo", styles['Heading2']))
        
        summary_data = [
            ['Métrica', 'Valor'],
            ['Total Llamadas', f"{data['summary']['total_calls']:,}"],
            ['Llamadas Contestadas', f"{data['summary']['answered_calls']:,}"],
            ['Tasa de Abandono', f"{data['summary']['abandon_rate']:.1f}%"],
            ['Tiempo Espera Promedio', f"{data['summary']['avg_wait_time']/60:.1f} min"],
            ['FCR', f"{data['summary']['fcr_rate']:.1f}%"],
            ['CSAT Promedio', f"{data['summary']['avg_csat']:.1f}/5"],
            ['Eficiencia Agentes', f"{data['summary']['avg_agent_efficiency']:.1f}%"],
        ]
        
        summary_table = Table(summary_data, colWidths=[3*inch, 2*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#667eea')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        story.append(summary_table)
        story.append(Spacer(1, 30))
        
        # Performance por centro
        if data['center_performance']['centers']:
            story.append(Paragraph("Performance por Centro", styles['Heading2']))
            
            center_data = [['Centro', 'Llamadas', 'Abandono %', 'CSAT', 'FCR %']]
            for i, center in enumerate(data['center_performance']['centers']):
                perf = data['center_performance']['performance_data'][i]
                center_data.append([
                    center,
                    f"{perf.get('total_calls', 0):,}",
                    f"{perf.get('abandon_rate', 0):.1f}%",
                    f"{perf.get('avg_csat', 0):.1f}",
                    f"{perf.get('fcr_rate', 0):.1f}%"
                ])
            
            center_table = Table(center_data, colWidths=[1.5*inch, 1*inch, 1*inch, 1*inch, 1*inch])
            center_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#667eea')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            
            story.append(center_table)
            story.append(Spacer(1, 30))
        
        # Recomendaciones
        if data['recommendations']:
            story.append(Paragraph("Recomendaciones BPI", styles['Heading2']))
            
            for i, rec in enumerate(data['recommendations'][:5], 1):
                rec_title = f"{i}. {rec['title']} ({rec['priority']})"
                story.append(Paragraph(rec_title, styles['Heading3']))
                story.append(Paragraph(rec['description'], styles['Normal']))
                story.append(Paragraph(f"<b>Impacto:</b> {rec['expected_impact']}", styles['Normal']))
                story.append(Paragraph(f"<b>Timeline:</b> {rec['timeline']} | <b>Inversión:</b> {rec['investment']}", styles['Normal']))
                story.append(Spacer(1, 15))
        
        # Construir PDF
        doc.build(story)
        logger.info(f"Reporte PDF generado: {output_path}")
        return output_path
    
    def send_email_report(self, report_path: str, config: ReportConfig) -> bool:
        """
        Envía el reporte por email
        
        Args:
            report_path: Path del archivo de reporte
            config: Configuración del reporte
            
        Returns:
            True si el envío fue exitoso, False en caso contrario
        """
        if not config.recipients or not self.smtp_config['username']:
            logger.warning("No hay recipients configurados o credenciales SMTP")
            return False
        
        try:
            # Configurar mensaje
            msg = MIMEMultipart()
            msg['From'] = self.smtp_config['username']
            msg['To'] = ', '.join(config.recipients)
            msg['Subject'] = f"Reporte Contact Center - {config.report_type.title()} - {config.period_start.strftime('%d/%m/%Y')}"
            
            # Cuerpo del email
            body = f"""
            Estimado/a,
            
            Adjunto encontrará el reporte {config.report_type} del Contact Center correspondiente al período:
            {config.period_start.strftime('%d/%m/%Y')} - {config.period_end.strftime('%d/%m/%Y')}
            
            El reporte incluye:
            - Métricas clave de performance
            - Análisis de tendencias
            - Recomendaciones de mejora BPI
            - Visualizaciones detalladas
            
            Para cualquier consulta, no dude en contactarme.
            
            Saludos cordiales,
            Sistema Automatizado de Reportes BPI
            Emergia Contact Center
            """
            
            msg.attach(MIMEText(body, 'plain'))
            
            # Adjuntar archivo
            with open(report_path, "rb") as attachment:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(attachment.read())
            
            encoders.encode_base64(part)
            part.add_header(
                'Content-Disposition',
                f'attachment; filename= {os.path.basename(report_path)}'
            )
            msg.attach(part)
            
            # Enviar email
            server = smtplib.SMTP(self.smtp_config['server'], self.smtp_config['port'])
            server.starttls()
            server.login(self.smtp_config['username'], self.smtp_config['password'])
            text = msg.as_string()
            server.sendmail(self.smtp_config['username'], config.recipients, text)
            server.quit()
            
            logger.info(f"Reporte enviado por email a: {', '.join(config.recipients)}")
            return True
            
        except Exception as e:
            logger.error(f"Error enviando email: {e}")
            return False
    
    def generate_report(self, config: ReportConfig) -> Dict[str, str]:
        """
        Genera reporte completo según configuración
        
        Args:
            config: Configuración del reporte
            
        Returns:
            Diccionario con paths de archivos generados
        """
        logger.info(f"Iniciando generación de reporte {config.report_type}")
        
        # Cargar datos
        if not self.load_data():
            return {}
        
        # Procesar datos
        processed_data = self.process_data(config)
        if not processed_data:
            return {}
        
        # Generar gráficos si se solicita
        charts = {}
        if config.include_charts:
            charts = self.generate_charts(processed_data)
        
        # Generar reportes según formato
        generated_files = {}
        
        if config.output_format in ['html', 'both']:
            html_path = self.generate_html_report(config, processed_data, charts)
            generated_files['html'] = html_path
            
            # Enviar por email si está configurado
            if config.auto_send:
                self.send_email_report(html_path, config)
        
        if config.output_format in ['pdf', 'both']:
            pdf_path = self.generate_pdf_report(config, processed_data)
            generated_files['pdf'] = pdf_path
            
            # Enviar por email si está configurado
            if config.auto_send:
                self.send_email_report(pdf_path, config)
        
        logger.info(f"Generación de reporte completada. Archivos: {list(generated_files.keys())}")
        return generated_files

def main():
    """Función principal del generador de reportes"""
    parser = argparse.ArgumentParser(description='Generador Automático de Reportes Contact Center')
    parser.add_argument('--tipo', choices=['semanal', 'mensual', 'ejecutivo', 'operacional', 'calidad'], 
                       default='semanal', help='Tipo de reporte a generar')
    parser.add_argument('--formato', choices=['html', 'pdf', 'both'], default='html', 
                       help='Formato de salida del reporte')
    parser.add_argument('--inicio', type=str, help='Fecha inicio (YYYY-MM-DD)')
    parser.add_argument('--fin', type=str, help='Fecha fin (YYYY-MM-DD)')
    parser.add_argument('--centros', nargs='+', default=['all'], 
                       help='Centros a incluir (all, Medellín, Manizales, etc.)')
    parser.add_argument('--email', nargs='+', help='Emails para envío automático')
    parser.add_argument('--datos', default='data/contact_center_data.json', 
                       help='Archivo de datos a procesar')
    
    args = parser.parse_args()
    
    # Configurar fechas por defecto según tipo de reporte
    if not args.inicio or not args.fin:
        today = datetime.date.today()
        if args.tipo == 'semanal':
            end_date = today
            start_date = today - datetime.timedelta(days=7)
        elif args.tipo == 'mensual':
            end_date = today
            start_date = today.replace(day=1)
        else:
            end_date = today
            start_date = today - datetime.timedelta(days=30)
    else:
        start_date = datetime.datetime.strptime(args.inicio, '%Y-%m-%d').date()
        end_date = datetime.datetime.strptime(args.fin, '%Y-%m-%d').date()
    
    # Crear configuración
    config = ReportConfig(
        report_type=args.tipo,
        output_format=args.formato,
        period_start=start_date,
        period_end=end_date,
        centers=args.centros,
        metrics=['all'],
        recipients=args.email or [],
        template_path='',
        output_path='reportes/output',
        include_charts=True,
        include_recommendations=True,
        auto_send=bool(args.email)
    )
    
    # Generar reporte
    generator = ContactCenterReportGenerator(args.datos)
    result = generator.generate_report(config)
    
    if result:
        print("\n✅ Reporte generado exitosamente!")
        print("📁 Archivos generados:")
        for format_type, file_path in result.items():
            print(f"   {format_type.upper()}: {file_path}")
        
        if config.auto_send and config.recipients:
            print(f"📧 Reporte enviado a: {', '.join(config.recipients)}")
    else:
        print("❌ Error generando reporte")
        exit(1)

if __name__ == "__main__":
    main()