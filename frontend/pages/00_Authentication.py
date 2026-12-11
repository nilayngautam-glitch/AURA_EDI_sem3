"""AURA Landing & Authentication Page (MVC View, No Sidebar)."""
from html import escape
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from frontend.config.settings import get_api_base_url
from frontend.controllers.auth_controller import AuthController
from frontend.services.api_client import APIClient
from frontend.services.auth_service import AuthService
from frontend.state import session, state_keys


def _load_landing_css() -> None:
    css_path = Path(__file__).resolve().parents[1] / "assets" / "styles" / "theme.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

    # Inline SVG data URIs for Sign In email & password input prefix icons
    user_svg = (
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='18' height='18' "
        "viewBox='0 0 24 24' fill='none' stroke='%238D90A0' stroke-width='2' "
        "stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2'/%3E"
        "%3Ccircle cx='12' cy='7' r='4'/%3E%3C/svg%3E"
    )
    lock_svg = (
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='18' height='18' "
        "viewBox='0 0 24 24' fill='none' stroke='%238D90A0' stroke-width='2' "
        "stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='3' y='11' width='18' height='11' rx='2' ry='2'/%3E"
        "%3Cpath d='M7 11V7a5 5 0 0 1 10 0v4'/%3E%3C/svg%3E"
    )
    org_svg = (
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='15' height='15' viewBox='0 0 24 24' "
        "fill='none' stroke='%23C3C6D7' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E"
        "%3Cpath d='M3 21h18'/%3E%3Cpath d='M5 21V7l8-4v18'/%3E%3Cpath d='M19 21V11l-6-4'/%3E"
        "%3Cpath d='M9 9v.01'/%3E%3Cpath d='M9 12v.01'/%3E%3Cpath d='M9 15v.01'/%3E%3Cpath d='M9 18v.01'/%3E%3C/svg%3E"
    )
    org_active_svg = org_svg.replace("%23C3C6D7", "%2322D3EE")
    bolt_svg = (
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='15' height='15' viewBox='0 0 24 24' "
        "fill='none' stroke='%23EEEFFF' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E"
        "%3Cpolygon points='13 2 3 14 12 14 11 22 21 10 12 10 13 2'/%3E%3C/svg%3E"
    )
    rocket_svg = (
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='15' height='15' viewBox='0 0 24 24' "
        "fill='none' stroke='%23090E19' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E"
        "%3Cpath d='M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z'/%3E"
        "%3Cpath d='m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z'/%3E%3C/svg%3E"
    )
    key_svg = (
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='14' height='14' viewBox='0 0 24 24' "
        "fill='none' stroke='%2322D3EE' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E"
        "%3Ccircle cx='7.5' cy='15.5' r='5.5'/%3E%3Cpath d='m21 2-9.6 9.6'/%3E%3Cpath d='m15.5 7.5 3 3L22 7l-3-3'/%3E%3C/svg%3E"
    )
    shield_svg = (
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='14' height='14' viewBox='0 0 24 24' "
        "fill='none' stroke='%2310B981' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E"
        "%3Cpath d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/%3E%3Cpath d='m9 12 2 2 4-4'/%3E%3C/svg%3E"
    )

    st.markdown(
        f"""
        <style>
        html {{
            scroll-behavior: smooth;
        }}

        /* Hide sidebar & Streamlit chrome completely on unauthenticated auth screen */
        [data-testid="stSidebar"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarNav"],
        header[data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"],
        .stDeployButton,
        #MainMenu {{
            display: none !important;
        }}

        /* Reserve space at top for the fixed navbar and fit full card in viewport */
        .block-container {{
            max-width: 1520px !important;
            padding-top: 84px !important;
            padding-bottom: 1.5rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
        }}

        /* --- Fixed Top Navbar (Image 2) --- */
        .aura-fixed-navbar {{
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            z-index: 9999;
            background: rgba(14, 19, 30, 0.92);
            backdrop-filter: blur(14px);
            -webkit-backdrop-filter: blur(14px);
            border-bottom: 1px solid #262E3F;
            box-shadow: 0 8px 28px rgba(0, 0, 0, 0.35);
        }}

        .aura-navbar-inner {{
            max-width: 1520px;
            margin: 0 auto;
            padding: 0 2rem;
            height: 72px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 20px;
        }}

        .aura-nav-brand {{
            display: flex;
            align-items: center;
            gap: 13px;
            text-decoration: none;
            transition: transform 0.2s ease;
        }}

        .aura-nav-brand:hover {{
            transform: translateY(-1px);
        }}

        .aura-nav-logo {{
            width: 40px;
            height: 40px;
            border-radius: 10px;
            background: rgba(37, 99, 235, 0.18);
            border: 1px solid rgba(59, 130, 246, 0.42);
            display: flex;
            align-items: center;
            justify-content: center;
            transition: border-color 0.2s ease, box-shadow 0.2s ease, background-color 0.2s ease;
        }}

        .aura-nav-brand:hover .aura-nav-logo {{
            border-color: #22D3EE;
            background: rgba(34, 211, 238, 0.16);
            box-shadow: 0 0 18px rgba(34, 211, 238, 0.28);
        }}

        .aura-nav-title {{
            font-size: 17px;
            font-weight: 700;
            color: #F1F5F9;
            line-height: 1.1;
            letter-spacing: 0.2px;
        }}

        .aura-nav-subtitle {{
            font-size: 10.5px;
            font-weight: 700;
            color: #22D3EE;
            letter-spacing: 0.9px;
            text-transform: uppercase;
            margin-top: 2px;
        }}

        .aura-nav-links {{
            display: flex !important;
            align-items: center !important;
            gap: 8px !important;
            flex-wrap: nowrap !important;
        }}

        .aura-nav-link {{
            font-size: 13.5px;
            font-weight: 500;
            color: #CBD5E1 !important;
            text-decoration: none !important;
            padding: 8px 14px;
            border-radius: 8px;
            border: 1px solid transparent;
            transition: color 0.2s ease, background-color 0.2s ease, border-color 0.2s ease, transform 0.2s ease;
        }}

        .aura-nav-link:hover {{
            color: #22D3EE !important;
            background: rgba(34, 211, 238, 0.08);
            border-color: rgba(34, 211, 238, 0.25);
            transform: translateY(-1px);
        }}

        .aura-health-pill {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 8px 16px;
            border-radius: 9999px;
            font-size: 12px;
            font-weight: 600;
            white-space: nowrap;
            transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
        }}

        .aura-health-pill:hover {{
            transform: translateY(-1px);
        }}

        .aura-health-pill--ok {{
            background: rgba(6, 78, 59, 0.30);
            border: 1px solid rgba(16, 185, 129, 0.45);
            color: #A7F3D0;
        }}

        .aura-health-pill--ok:hover {{
            border-color: #10B981;
            box-shadow: 0 0 18px rgba(16, 185, 129, 0.25);
        }}

        .aura-health-pill--err {{
            background: rgba(127, 29, 29, 0.36);
            border: 1px solid rgba(239, 68, 68, 0.45);
            color: #FECACA;
        }}

        .aura-health-pill--err:hover {{
            border-color: #EF4444;
            box-shadow: 0 0 18px rgba(239, 68, 68, 0.25);
        }}

        /* --- Hero & Feature Cards --- */
        .aura-anchor {{
            scroll-margin-top: 96px;
        }}

        .aura-hero-badge {{
            display: inline-flex;
            align-items: center;
            padding: 6px 14px;
            border-radius: 9999px;
            background: rgba(3, 181, 211, 0.16);
            border: 1px solid rgba(34, 211, 238, 0.42);
            font-size: 11px;
            font-weight: 700;
            color: #22D3EE;
            letter-spacing: 0.7px;
            text-transform: uppercase;
            transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
        }}

        .aura-hero-badge:hover {{
            transform: translateY(-1px);
            border-color: #22D3EE;
            box-shadow: 0 0 18px rgba(34, 211, 238, 0.22);
        }}

        .aura-hero-title {{
            margin: 18px 0 16px 0 !important;
            font-size: clamp(27px, 2.5vw, 34px) !important;
            font-weight: 700 !important;
            line-height: 1.16 !important;
            color: #F1F5F9 !important;
            letter-spacing: -0.02em !important;
        }}

        .aura-hero-desc {{
            margin: 0 !important;
            font-size: 14.5px !important;
            line-height: 1.62 !important;
            color: #C3C6D7 !important;
            max-width: 660px;
        }}

        .aura-feature-grid {{
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 14px;
            margin: 22px 0 18px 0;
        }}

        .aura-feature-card {{
            border-radius: 14px;
            background: #171C28;
            padding: 20px;
            transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease, background-color 0.22s ease;
        }}

        .aura-feature-card:hover {{
            transform: translateY(-3px);
            background: #1B2130;
        }}

        .aura-card-cyan {{
            border: 1px solid rgba(34, 211, 238, 0.30);
        }}
        .aura-card-cyan:hover {{
            border-color: rgba(34, 211, 238, 0.75);
            box-shadow: 0 10px 26px rgba(34, 211, 238, 0.12);
        }}

        .aura-card-purple {{
            border: 1px solid rgba(139, 92, 246, 0.30);
        }}
        .aura-card-purple:hover {{
            border-color: rgba(139, 92, 246, 0.78);
            box-shadow: 0 10px 26px rgba(139, 92, 246, 0.14);
        }}

        .aura-card-blue {{
            border: 1px solid rgba(59, 130, 246, 0.30);
        }}
        .aura-card-blue:hover {{
            border-color: rgba(59, 130, 246, 0.78);
            box-shadow: 0 10px 26px rgba(59, 130, 246, 0.14);
        }}

        .aura-card-green {{
            border: 1px solid rgba(16, 185, 129, 0.30);
        }}
        .aura-card-green:hover {{
            border-color: rgba(16, 185, 129, 0.78);
            box-shadow: 0 10px 26px rgba(16, 185, 129, 0.14);
        }}

        .aura-feature-head {{
            display: flex;
            align-items: center;
            gap: 10px;
            font-size: 15px;
            font-weight: 600;
            color: #F1F5F9;
            margin-bottom: 8px;
        }}

        .aura-feature-icon {{
            width: 30px;
            height: 30px;
            border-radius: 8px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}

        .aura-feature-body {{
            font-size: 13px;
            color: #C3C6D7;
            line-height: 1.52;
        }}

        .aura-benchmark-strip {{
            border: 1px solid rgba(34, 211, 238, 0.38);
            border-radius: 14px;
            background: #141925;
            padding: 16px 20px;
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 12px;
            transition: border-color 0.22s ease, box-shadow 0.22s ease;
        }}

        .aura-benchmark-strip:hover {{
            border-color: rgba(34, 211, 238, 0.75);
            box-shadow: 0 8px 24px rgba(34, 211, 238, 0.10);
        }}

        .aura-bench-item {{
            padding: 4px 6px;
            border-radius: 8px;
            transition: background-color 0.2s ease, transform 0.2s ease;
        }}

        .aura-bench-item:hover {{
            background: rgba(37, 99, 235, 0.10);
            transform: translateY(-1px);
        }}

        .aura-bench-val {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 15.5px;
            font-weight: 700;
            line-height: 1.25;
        }}

        .aura-bench-lbl {{
            font-size: 12.5px;
            color: #C3C6D7;
            margin-top: 2px;
        }}

        /* --- Auth Box (Images 3 & 4) --- */
        .st-key-aura_auth_card,
        .st-key-aura_auth_card > div {{
            background-color: #131823 !important;
            border-color: #262E3F !important;
            border-radius: 16px !important;
        }}

        .st-key-aura_auth_card {{
            padding: 18px 20px 16px 20px !important;
            box-shadow: 0 18px 42px rgba(0, 0, 0, 0.45) !important;
            transition: border-color 0.22s ease, box-shadow 0.22s ease !important;
        }}

        .st-key-aura_auth_card:hover {{
            border-color: rgba(34, 211, 238, 0.45) !important;
        }}

        .st-key-aura_auth_card [data-testid="stVerticalBlock"] {{
            gap: 0.55rem !important;
        }}

        .st-key-aura_auth_card [data-testid="stForm"] [data-testid="stVerticalBlock"] {{
            gap: 0.65rem !important;
        }}

        .aura-auth-title {{
            font-size: 19px;
            font-weight: 700;
            color: #F1F5F9;
            line-height: 1.25;
            margin-bottom: 6px;
        }}

        .aura-auth-subtitle {{
            font-size: 13px;
            color: #94A3B8;
            line-height: 1.45;
            margin-bottom: 14px;
        }}

        /* Segmented Tab Container */
        .st-key-aura_auth_tabs {{
            background-color: #0B0F18 !important;
            border: 1px solid #232A3B !important;
            border-radius: 11px !important;
            padding: 4px !important;
            margin-bottom: 8px !important;
        }}

        .st-key-auth_tab_signin button,
        .st-key-auth_tab_signup button {{
            min-height: 40px !important;
            border-radius: 8px !important;
            font-size: 12.5px !important;
            font-weight: 600 !important;
            transition: all 0.2s ease !important;
        }}

        .st-key-auth_tab_signin button[kind="primary"],
        .st-key-auth_tab_signup button[kind="primary"],
        .st-key-auth_tab_signin button[data-testid="stBaseButton-primary"],
        .st-key-auth_tab_signup button[data-testid="stBaseButton-primary"] {{
            background: rgba(29, 78, 216, 0.22) !important;
            background-color: rgba(29, 78, 216, 0.22) !important;
            border: 1px solid rgba(34, 211, 238, 0.55) !important;
            color: #22D3EE !important;
            box-shadow: 0 0 12px rgba(34, 211, 238, 0.14) !important;
        }}

        .st-key-auth_tab_signin button[kind="primary"] p,
        .st-key-auth_tab_signup button[kind="primary"] p,
        .st-key-auth_tab_signin button[data-testid="stBaseButton-primary"] p,
        .st-key-auth_tab_signup button[data-testid="stBaseButton-primary"] p {{
            color: #22D3EE !important;
        }}

        .st-key-auth_tab_signin button[kind="primary"]:hover,
        .st-key-auth_tab_signup button[kind="primary"]:hover,
        .st-key-auth_tab_signin button[data-testid="stBaseButton-primary"]:hover,
        .st-key-auth_tab_signup button[data-testid="stBaseButton-primary"]:hover {{
            background: rgba(37, 99, 235, 0.30) !important;
            border-color: #22D3EE !important;
            color: #67E8F9 !important;
        }}

        .st-key-auth_tab_signin button[kind="secondary"],
        .st-key-auth_tab_signup button[kind="secondary"],
        .st-key-auth_tab_signin button[data-testid="stBaseButton-secondary"],
        .st-key-auth_tab_signup button[data-testid="stBaseButton-secondary"] {{
            background: transparent !important;
            border: 1px solid transparent !important;
            color: #C3C6D7 !important;
        }}

        .st-key-auth_tab_signin button[kind="secondary"]:hover,
        .st-key-auth_tab_signup button[kind="secondary"]:hover {{
            background: rgba(30, 41, 59, 0.55) !important;
            border-color: rgba(59, 130, 246, 0.35) !important;
            color: #FFFFFF !important;
        }}

        /* Form Labels & Inputs inside Auth Card */
        .st-key-aura_auth_card label[data-testid="stWidgetLabel"] p {{
            font-size: 11px !important;
            font-weight: 700 !important;
            letter-spacing: 0.6px !important;
            text-transform: uppercase !important;
            color: #CBD5E1 !important;
            margin-bottom: 4px !important;
        }}

        .st-key-aura_auth_card [data-testid="stCheckbox"] label p {{
            font-size: 12.5px !important;
            font-weight: 500 !important;
            letter-spacing: normal !important;
            text-transform: none !important;
            color: #CBD5E1 !important;
        }}

        .st-key-aura_auth_card div[data-baseweb="input"] > div,
        .st-key-aura_auth_card div[data-baseweb="select"] > div {{
            background-color: #0D121D !important;
            border: 1px solid #262E3F !important;
            border-radius: 9px !important;
            min-height: 36px !important;
            transition: border-color 0.2s ease, box-shadow 0.2s ease, background-color 0.2s ease !important;
        }}

        .st-key-aura_auth_card div[data-baseweb="input"] > div:hover,
        .st-key-aura_auth_card div[data-baseweb="select"] > div:hover {{
            border-color: #3B82F6 !important;
            background-color: #101726 !important;
        }}

        .st-key-aura_auth_card div[data-baseweb="input"] > div:focus-within,
        .st-key-aura_auth_card div[data-baseweb="select"] > div:focus-within {{
            border-color: #22D3EE !important;
            box-shadow: 0 0 0 2px rgba(34, 211, 238, 0.16) !important;
        }}

        .st-key-aura_auth_card div[data-baseweb="input"] input,
        .st-key-aura_auth_card div[data-baseweb="select"] span {{
            font-size: 13.5px !important;
            color: #F1F5F9 !important;
        }}

        .st-key-aura_auth_card div[data-baseweb="input"] input::placeholder {{
            color: #64748B !important;
            font-size: 13.5px !important;
        }}

        /* Prefix icons for Sign In email & password inputs */
        .st-key-signin_email div[data-baseweb="input"] > div::before,
        .st-key-signin_password div[data-baseweb="input"] > div::before {{
            content: "" !important;
            display: inline-block !important;
            width: 16px !important;
            height: 16px !important;
            min-width: 16px !important;
            margin-left: 11px !important;
            margin-right: 2px !important;
            align-self: center !important;
            background-size: 16px 16px !important;
            background-repeat: no-repeat !important;
        }}

        .st-key-signin_email div[data-baseweb="input"] > div::before {{
            background-image: url("{user_svg}") !important;
        }}

        .st-key-signin_password div[data-baseweb="input"] > div::before {{
            background-image: url("{lock_svg}") !important;
        }}

        /* Forgot Password inline disclosure */
        .aura-forgot-wrap {{
            text-align: right;
            padding-top: 4px;
        }}

        .aura-forgot-wrap summary {{
            list-style: none;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
            color: #22D3EE;
            display: inline-block;
            transition: color 0.2s ease, text-decoration-color 0.2s ease;
        }}

        .aura-forgot-wrap summary::-webkit-details-marker {{
            display: none;
        }}

        .aura-forgot-wrap summary:hover {{
            color: #67E8F9;
            text-decoration: underline;
        }}

        .aura-forgot-note {{
            margin-top: 8px;
            padding: 10px 12px;
            border-radius: 8px;
            background: rgba(15, 23, 42, 0.9);
            border: 1px solid rgba(34, 211, 238, 0.30);
            color: #CBD5E1;
            font-size: 13px;
            text-align: left;
            line-height: 1.45;
        }}

        /* Primary Submit CTA: Sign In (Electric Blue - Image 3) */
        .st-key-auth_signin_submit button,
        .st-key-auth_signin_submit button[data-testid="stBaseButton-primaryFormSubmit"] {{
            background: #2563EB !important;
            border: 1px solid #3B82F6 !important;
            color: #EEEFFF !important;
            min-height: 44px !important;
            border-radius: 10px !important;
            font-size: 13.5px !important;
            font-weight: 700 !important;
            letter-spacing: 0.2px !important;
            transition: transform 0.18s ease, box-shadow 0.2s ease, background-color 0.2s ease !important;
        }}

        .st-key-auth_signin_submit button:hover,
        .st-key-auth_signin_submit button[data-testid="stBaseButton-primaryFormSubmit"]:hover {{
            transform: translateY(-1px) !important;
            background: #3B82F6 !important;
            box-shadow: 0 8px 24px rgba(37, 99, 235, 0.45) !important;
        }}

        /* Primary Submit CTA: Create Organization (Bright Cyan - Image 4) */
        .st-key-auth_signup_submit button {{
            background: linear-gradient(180deg, #06B6D4 0%, #0891B2 100%) !important;
            border: 1px solid #22D3EE !important;
            color: #090E19 !important;
            min-height: 50px !important;
            border-radius: 10px !important;
            font-size: 13.5px !important;
            font-weight: 700 !important;
            letter-spacing: 0.2px !important;
            transition: transform 0.18s ease, box-shadow 0.2s ease, filter 0.2s ease !important;
        }}

        .st-key-auth_signup_submit button:hover {{
            transform: translateY(-1px) !important;
            filter: brightness(1.08) !important;
            box-shadow: 0 8px 24px rgba(6, 182, 212, 0.42) !important;
            color: #05080F !important;
        }}

        /* Enterprise Identity Divider */
        .aura-auth-divider {{
            display: flex;
            align-items: center;
            gap: 14px;
            margin: 8px 0 8px 0;
            color: #94A3B8;
            font-size: 12px;
            font-weight: 700;
            letter-spacing: 0.9px;
            text-transform: uppercase;
        }}

        .aura-auth-divider::before,
        .aura-auth-divider::after {{
            content: "";
            flex: 1;
            height: 1px;
            background: #232A3B;
        }}

        /* SSO Buttons (Image 3) */
        .st-key-aura_sso_okta button,
        .st-key-aura_sso_google button {{
            background-color: #171D2B !important;
            border: 1px solid #2A3347 !important;
            color: #E2E8F0 !important;
            min-height: 36px !important;
            border-radius: 9px !important;
            font-size: 12.5px !important;
            font-weight: 600 !important;
            transition: transform 0.18s ease, border-color 0.2s ease, background-color 0.2s ease, box-shadow 0.2s ease !important;
        }}

        /* Cyan dot before Sign In to Account */
        .st-key-auth_tab_signin button p::before,
        .st-key-auth_tab_signin button [data-testid="stMarkdownContainer"] p::before {{
            content: "" !important;
            display: inline-block !important;
            width: 7px !important;
            height: 7px !important;
            border-radius: 9999px !important;
            background-color: #22D3EE !important;
            margin-right: 8px !important;
            vertical-align: 1px !important;
        }}

        /* Vector SVG icons for tabs, submit CTAs, and SSO buttons */
        .st-key-auth_tab_signup button p::before,
        .st-key-auth_tab_signup button [data-testid="stMarkdownContainer"] p::before,
        .st-key-auth_signin_submit button p::before,
        .st-key-auth_signin_submit button [data-testid="stMarkdownContainer"] p::before,
        .st-key-auth_signup_submit button p::before,
        .st-key-auth_signup_submit button [data-testid="stMarkdownContainer"] p::before,
        .st-key-aura_sso_okta button p::before,
        .st-key-aura_sso_okta button [data-testid="stMarkdownContainer"] p::before,
        .st-key-aura_sso_google button p::before,
        .st-key-aura_sso_google button [data-testid="stMarkdownContainer"] p::before {{
            content: "" !important;
            display: inline-block !important;
            width: 15px !important;
            height: 15px !important;
            margin-right: 7px !important;
            vertical-align: -2.5px !important;
            background-size: 15px 15px !important;
            background-repeat: no-repeat !important;
        }}

        .st-key-auth_tab_signup button p::before,
        .st-key-auth_tab_signup button [data-testid="stMarkdownContainer"] p::before {{
            background-image: url("{org_svg}") !important;
        }}

        .st-key-auth_tab_signup button[kind="primary"] p::before,
        .st-key-auth_tab_signup button[kind="primary"] [data-testid="stMarkdownContainer"] p::before,
        .st-key-auth_tab_signup button[data-testid="stBaseButton-primary"] p::before,
        .st-key-auth_tab_signup button[data-testid="stBaseButton-primary"] [data-testid="stMarkdownContainer"] p::before {{
            background-image: url("{org_active_svg}") !important;
        }}

        .st-key-auth_signin_submit button p::before,
        .st-key-auth_signin_submit button [data-testid="stMarkdownContainer"] p::before {{
            background-image: url("{bolt_svg}") !important;
        }}

        .st-key-auth_signup_submit button p::before,
        .st-key-auth_signup_submit button [data-testid="stMarkdownContainer"] p::before {{
            background-image: url("{rocket_svg}") !important;
        }}

        .st-key-aura_sso_okta button p::before,
        .st-key-aura_sso_okta button [data-testid="stMarkdownContainer"] p::before {{
            background-image: url("{key_svg}") !important;
        }}

        .st-key-aura_sso_google button p::before,
        .st-key-aura_sso_google button [data-testid="stMarkdownContainer"] p::before {{
            background-image: url("{shield_svg}") !important;
        }}

        /* Security Footer inside Card */
        .aura-card-security-footer {{
            margin-top: 14px;
            padding-top: 14px;
            border-top: 1px solid #232A3B;
            text-align: center;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11.5px;
            line-height: 1.7;
            color: #94A3B8;
        }}

        .aura-card-security-footer span {{
            transition: color 0.2s ease;
        }}

        .aura-card-security-footer span:hover {{
            color: #E2E8F0;
        }}

        /* Bottom Page Footer */
        .aura-page-footer {{
            margin-top: 28px;
            border-top: 1px solid #262E3F;
            padding-top: 12px;
            display: flex;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 10px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 14px;
            color: #8D90A0;
        }}

        .aura-page-footer-badge {{
            color: #A7F3D0;
            transition: color 0.2s ease;
        }}

        .aura-page-footer-badge:hover {{
            color: #34D399;
        }}

        @media (max-width: 980px) {{
            .aura-nav-links {{
                display: none;
            }}
            .aura-feature-grid {{
                grid-template-columns: 1fr;
            }}
            .aura-benchmark-strip {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _persist_auth_session(auth_res) -> None:
    st.session_state.pop(state_keys.LOGIN_TENANTS, None)
    st.session_state[state_keys.ACCESS_TOKEN] = auth_res.access_token
    st.session_state[state_keys.USER] = auth_res.user.model_dump()
    st.session_state[state_keys.TENANT] = auth_res.tenant.model_dump()
    st.session_state[state_keys.ROLES] = sorted({r.upper() for r in auth_res.roles})
    st.session_state[state_keys.ACTIVE_PAGE] = "Dashboard"


def render_authentication_page() -> None:
    _load_landing_css()
    session.init_session_defaults()

    controller = AuthController(AuthService(APIClient()))
    summary = controller.load_landing_summary()
    api_docs_url = f"{get_api_base_url().rstrip('/')}/docs"

    if summary.api_healthy:
        health_pill = (
            '<span class="aura-health-pill aura-health-pill--ok">'
            '<span style="width:8px;height:8px;border-radius:9999px;background:#10B981;display:inline-block;"></span>'
            "All Systems Operational</span>"
        )
    else:
        health_pill = (
            '<span class="aura-health-pill aura-health-pill--err">'
            '<span style="width:8px;height:8px;border-radius:9999px;background:#EF4444;display:inline-block;"></span>'
            "API Disconnected</span>"
        )

    # --- Fixed Global Landing Navbar (Image 2, without Contact Enterprise Sales button) ---
    st.markdown(
        f"""
        <header class="aura-fixed-navbar">
            <div class="aura-navbar-inner">
                <a href="#platform-architecture" class="aura-nav-brand">
                    <div class="aura-nav-logo">
                        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#22D3EE" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path>
                            <path d="M9 12l2 2 4-4"></path>
                        </svg>
                    </div>
                    <div>
                        <div class="aura-nav-title">AURA</div>
                        <div class="aura-nav-subtitle">RETENTION AI</div>
                    </div>
                </a>
                <nav class="aura-nav-links" aria-label="Primary navigation">
                    <a href="#platform-architecture" class="aura-nav-link">Platform Architecture</a>
                    <a href="#multi-agent-swarm" class="aura-nav-link">Multi-Agent Swarm</a>
                    <a href="#model-certification" class="aura-nav-link">Model Certification</a>
                    <a href="{escape(api_docs_url)}" target="_blank" rel="noopener noreferrer" class="aura-nav-link">Documentation (/docs)</a>
                </nav>
                <div>{health_pill}</div>
            </div>
        </header>
        """,
        unsafe_allow_html=True,
    )

    # --- Main Split-Screen Hero & Auth Workspace ---
    left_col, right_col = st.columns([1.22, 1.0], gap="large")

    with left_col:
        st.markdown(
            f"""
            <div id="platform-architecture" class="aura-anchor" style="margin-bottom:18px;">
                <span class="aura-hero-badge">AUTONOMOUS RETENTION INTELLIGENCE</span>
                <h1 class="aura-hero-title">
                    Predict Customer Churn.<br>
                    Orchestrate Interventions.<br>
                    <span style="color:#22D3EE;">Protect Recurring Revenue.</span>
                </h1>
                <p class="aura-hero-desc">
                    An enterprise-grade, local-first intelligence platform combining cost-constrained XGBoost machine learning, 5-agent LangGraph swarms with human approval checkpoints, and strict multi-tenant data isolation.
                </p>
            </div>
            <div id="multi-agent-swarm" class="aura-anchor aura-feature-grid">
                <div class="aura-feature-card aura-card-cyan">
                    <div class="aura-feature-head">
                        <span class="aura-feature-icon" style="background:rgba(3,181,211,0.18);border:1px solid rgba(34,211,238,0.35);">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#22D3EE" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <path d="M12 2a10 10 0 1 0 10 10"></path>
                                <path d="M12 6a6 6 0 1 0 6 6"></path>
                                <circle cx="12" cy="12" r="2" fill="#22D3EE"></circle>
                                <line x1="12" y1="2" x2="12" y2="10"></line>
                            </svg>
                        </span>
                        <span>Cost-Constrained ML Core</span>
                    </div>
                    <div class="aura-feature-body">
                        XGBoost pipeline tuned to {escape(summary.decision_threshold)} operational threshold under a {escape(summary.capacity_pct)} outreach capacity constraint.
                    </div>
                </div>
                <div class="aura-feature-card aura-card-purple">
                    <div class="aura-feature-head">
                        <span class="aura-feature-icon" style="background:rgba(125,76,231,0.22);border:1px solid rgba(139,92,246,0.38);">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#D0BCFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <path d="M12 8V4H8"></path>
                                <rect x="4" y="8" width="16" height="12" rx="2"></rect>
                                <path d="M2 14h2"></path>
                                <path d="M20 14h2"></path>
                                <path d="M15 13v2"></path>
                                <path d="M9 13v2"></path>
                            </svg>
                        </span>
                        <span>5-Agent LangGraph Swarm</span>
                    </div>
                    <div class="aura-feature-body">
                        Detect → Diagnose → Predict → Strategy → Execute with persistent SQLite checkpointing and human sign-off.
                    </div>
                </div>
                <div class="aura-feature-card aura-card-blue">
                    <div class="aura-feature-head">
                        <span class="aura-feature-icon" style="background:rgba(37,99,235,0.22);border:1px solid rgba(59,130,246,0.38);">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#B4C5FF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <path d="m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"></path>
                                <path d="m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"></path>
                                <path d="M7 21h10"></path>
                                <path d="M12 3v18"></path>
                                <path d="M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2"></path>
                            </svg>
                        </span>
                        <span>Multi-Criteria Optimization (MCIA)</span>
                    </div>
                    <div class="aura-feature-body">
                        Algorithmic intervention ranking balancing Money, Time, Relationship, and Feasibility utility scores.
                    </div>
                </div>
                <div class="aura-feature-card aura-card-green">
                    <div class="aura-feature-head">
                        <span class="aura-feature-icon" style="background:rgba(6,78,59,0.35);border:1px solid rgba(16,185,129,0.38);">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#10B981" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path>
                            </svg>
                        </span>
                        <span>Zero-Leakage Tenant Silos</span>
                    </div>
                    <div class="aura-feature-body">
                        Strict tenant_id isolation in SQLite/PostgreSQL with Zero-PII LLM prompt scrubbing and audit logging.
                    </div>
                </div>
            </div>
            <div id="model-certification" class="aura-anchor aura-benchmark-strip">
                <div class="aura-bench-item">
                    <div class="aura-bench-val" style="color:#22D3EE;">12,000</div>
                    <div class="aura-bench-lbl">Demo Dataset Rows</div>
                </div>
                <div class="aura-bench-item">
                    <div class="aura-bench-val" style="color:#A7F3D0;">{escape(summary.specificity_pct)}</div>
                    <div class="aura-bench-lbl">Test Specificity</div>
                </div>
                <div class="aura-bench-item">
                    <div class="aura-bench-val" style="color:#F1F5F9;">{escape(summary.roc_auc)}</div>
                    <div class="aura-bench-lbl">Test ROC-AUC</div>
                </div>
                <div class="aura-bench-item">
                    <div class="aura-bench-val" style="color:#D0BCFF;">Zero</div>
                    <div class="aura-bench-lbl">Cross-Tenant Leakage</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right_col:
        with st.container(border=True, key="aura_auth_card"):
            st.markdown(
                """
                <div>
                    <div class="aura-auth-title">Access Enterprise Workspace</div>
                    <div class="aura-auth-subtitle">Sign in to your organization or provision a new isolated tenant database.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            st.session_state.setdefault("auth_mode", "signin")
            with st.container(border=True, key="aura_auth_tabs"):
                m1, m2 = st.columns(2, gap="small")
                with m1:
                    if st.button(
                        "Sign In to Account",
                        key="auth_tab_signin",
                        type="primary" if st.session_state["auth_mode"] == "signin" else "secondary",
                        use_container_width=True,
                    ):
                        st.session_state["auth_mode"] = "signin"
                        st.rerun()
                with m2:
                    if st.button(
                        "Create Organization",
                        key="auth_tab_signup",
                        type="primary" if st.session_state["auth_mode"] == "signup" else "secondary",
                        use_container_width=True,
                    ):
                        st.session_state["auth_mode"] = "signup"
                        st.rerun()

            if st.session_state["auth_mode"] == "signin":
                with st.form("aura_signin_form", border=False):
                    email = st.text_input(
                        "WORK EMAIL ADDRESS",
                        placeholder="elena.r@veritas.tech",
                        key="signin_email",
                    )
                    password = st.text_input(
                        "PASSWORD",
                        type="password",
                        placeholder="••••••••••••••",
                        key="signin_password",
                    )

                    tenants = st.session_state.get(state_keys.LOGIN_TENANTS) or []
                    org_options = tenants if tenants else [
                        {"id": "", "name": "Auto-detect organization (Multi-tenant resolution)"}
                    ]
                    selected_tenant = st.selectbox(
                        "SELECT ORGANIZATION (MULTI-TENANT RESOLUTION)",
                        org_options,
                        format_func=lambda t: t.get("name", t.get("id", "")),
                        key="signin_org_select",
                    )

                    c_rem, c_forgot = st.columns([1.85, 1.0])
                    with c_rem:
                        st.checkbox(
                            "Remember active session for 60 minutes (JWT)",
                            value=True,
                            key="signin_remember_jwt",
                        )
                    with c_forgot:
                        st.markdown(
                            """
                            <details class="aura-forgot-wrap">
                                <summary>Forgot password?</summary>
                                <div class="aura-forgot-note">
                                    Contact your organization owner or administrator to issue a credential reset.
                                </div>
                            </details>
                            """,
                            unsafe_allow_html=True,
                        )

                    submitted = st.form_submit_button(
                        "Sign In to Command Center →",
                        key="auth_signin_submit",
                        type="primary",
                        use_container_width=True,
                    )

                if submitted:
                    tid = selected_tenant.get("id") or None
                    auth_res, tenant_choices, err = controller.sign_in(
                        email=email,
                        password=password,
                        tenant_id=tid,
                    )
                    if tenant_choices:
                        st.session_state[state_keys.LOGIN_TENANTS] = tenant_choices
                        st.warning(err)
                        st.rerun()
                    elif err:
                        st.error(err)
                    elif auth_res:
                        _persist_auth_session(auth_res)
                        st.rerun()

                st.markdown(
                    '<div class="aura-auth-divider">OR CONTINUE WITH ENTERPRISE IDENTITY</div>',
                    unsafe_allow_html=True,
                )

                sso1, sso2 = st.columns(2, gap="small")
                with sso1:
                    if st.button("Okta Verify / SAML 2.0", key="aura_sso_okta", use_container_width=True):
                        st.info(
                            "Okta Verify / SAML 2.0 requires enterprise Identity Provider configuration on the backend. "
                            "Use your Work Email and Password above to sign in."
                        )
                with sso2:
                    if st.button("Google Workspace SSO", key="aura_sso_google", use_container_width=True):
                        st.info(
                            "Google Workspace SSO requires OAuth client credentials on the backend. "
                            "Use your Work Email and Password above to sign in."
                        )
            else:
                with st.form("aura_signup_form", border=False):
                    full_name = st.text_input(
                        "FULL NAME",
                        placeholder="Elena Rostova",
                        key="signup_full_name",
                    )
                    email = st.text_input(
                        "WORK EMAIL",
                        placeholder="elena.r@veritas.tech",
                        key="signup_email",
                    )
                    password = st.text_input(
                        "SECURE PASSWORD",
                        type="password",
                        placeholder="Minimum 12 characters",
                        key="signup_password",
                    )
                    c_org, c_ind = st.columns(2, gap="small")
                    with c_org:
                        org_name = st.text_input(
                            "ORGANIZATION NAME",
                            placeholder="Veritas Technologies Ltd.",
                            key="signup_org_name",
                        )
                    with c_ind:
                        industry = st.selectbox(
                            "INDUSTRY",
                            ["SaaS", "Fintech", "E-Commerce", "Healthcare", "Other"],
                            key="signup_industry",
                        )

                    submitted = st.form_submit_button(
                        "Provision Isolated Tenant & Workspace →",
                        key="auth_signup_submit",
                        type="primary",
                        use_container_width=True,
                    )

                if submitted:
                    auth_res, err = controller.create_organization(
                        full_name=full_name,
                        email=email,
                        password=password,
                        organization_name=org_name,
                        industry=industry,
                    )
                    if err:
                        st.error(err)
                    elif auth_res:
                        _persist_auth_session(auth_res)
                        st.rerun()

            st.markdown(
                """
                <div class="aura-card-security-footer">
                    <span>
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#22D3EE" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px;margin-right:4px;">
                            <rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect>
                            <path d="M7 11V7a5 5 0 0 1 10 0v4"></path>
                        </svg>scrypt Password Hashing
                    </span> &nbsp;·&nbsp;
                    <span>
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#10B981" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px;margin-right:4px;">
                            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path>
                        </svg>Multi-Tenant SQLite/PostgreSQL Isolation
                    </span> &nbsp;·&nbsp;<br>
                    <span>
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#D0BCFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px;margin-right:4px;">
                            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>
                        </svg>JWT HS256 Authentication
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # --- Footer ---
    st.markdown(
        """
        <div class="aura-page-footer">
            <span>AURA Retention Intelligence Platform v1.0.0 · Local-First Architecture · Synthetic Demonstration Workspace.</span>
            <span class="aura-page-footer-badge">Local-First Encrypted</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    st.set_page_config(
        page_title="AURA — Authentication",
        page_icon="◈",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    render_authentication_page()
