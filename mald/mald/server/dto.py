"""
File: dto.py

Description: Collection of possible requests from clients

@author Derek Garcia
"""

from pydantic import BaseModel


class DownloadRequest(BaseModel):
    url: str


class InjectCommandRequest(BaseModel):
    payload: str
