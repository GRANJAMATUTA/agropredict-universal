"""AgroPredict Universal — MVP de inteligência comercial agrícola."""

__version__ = "0.1.0"

from .config import load_config
from .models import Client, Opportunity, ReportContext, SourceResult
from .pipeline import AgroPredictPipeline, load_clients

__all__ = ["AgroPredictPipeline", "Client", "Opportunity", "ReportContext", "SourceResult", "load_clients", "load_config"]
