from setuptools import find_packages, setup

setup(
    name="ema-crossover-bot",
    version="0.2.0",
    description="EMA 均线交叉策略提醒机器人（加密货币 / 链上股票 + 企业微信 + Web 配置）",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    include_package_data=True,
    package_data={
        "ema_bot.web": [
            "templates/*.html",
            "static/*",
        ],
    },
    python_requires=">=3.10",
    install_requires=[
        "requests>=2.31.0,<3.0.0",
        "PyYAML>=6.0.1,<7.0.0",
        "pandas>=2.1.0,<3.0.0",
        "fastapi>=0.110.0,<1.0.0",
        "uvicorn[standard]>=0.27.0,<1.0.0",
        "jinja2>=3.1.0,<4.0.0",
        "python-multipart>=0.0.9,<1.0.0",
        "itsdangerous>=2.1.0,<3.0.0",
    ],
    entry_points={
        "console_scripts": [
            "ema-bot=ema_bot.main:main",
            "ema-bot-web=ema_bot.web.__main__:main",
        ],
    },
)
