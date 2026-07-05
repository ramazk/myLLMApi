from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class Provider(Base):
    __tablename__ = "providers"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    base_url = Column(String, nullable=False)
    
    account_providers = relationship("AccountProvider", back_populates="provider", cascade="all, delete")

class Account(Base):
    __tablename__ = "accounts"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    proxy_url = Column(String, nullable=True)

    account_providers = relationship("AccountProvider", back_populates="account", cascade="all, delete")

class AccountProvider(Base):
    __tablename__ = "account_providers"
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    provider_id = Column(Integer, ForeignKey("providers.id"), nullable=False)
    api_key = Column(String, nullable=False)

    account = relationship("Account", back_populates="account_providers")
    provider = relationship("Provider", back_populates="account_providers")
    access_keys = relationship("AccessKey", back_populates="account_provider", cascade="all, delete")

class AccessKey(Base):
    __tablename__ = "access_keys"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    key = Column(String, unique=True, index=True, nullable=False)
    account_provider_id = Column(Integer, ForeignKey("account_providers.id"), nullable=False)

    account_provider = relationship("AccountProvider", back_populates="access_keys")
