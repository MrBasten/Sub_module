"""
Fake Payment Gateway Package

This package provides a fake payment gateway service for testing and development
purposes. It simulates payment processing with configurable error probability
and various error codes.
"""
from .gateway import FakePaymentErrorCodes, FakePaymentGateway

__all__ = ['FakePaymentGateway', 'FakePaymentErrorCodes']
