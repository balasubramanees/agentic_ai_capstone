from langchain.tools import tool

@tool
def calculate_interest(principal: float, rate: float, time_years: float, compound: bool = False):
    """Calculates simple or compound interest for banking products."""
    if compound:
        amount = principal * (pow((1 + rate / 100), time_years))
        interest = amount - principal
    else:
        interest = (principal * rate * time_years) / 100
    return f"The calculated interest is {interest:.2f}."

@tool
def financial_forecast(current_savings: float, monthly_contribution: float, annual_return_rate: float, years: float):
    """Forecasts future wealth based on a savings goal and expected market returns."""
    months = years * 12
    monthly_rate = (annual_return_rate / 100) / 12
    
    # Future Value of a Series formula
    fv = current_savings * (1 + monthly_rate)**months + \
         monthly_contribution * (((1 + monthly_rate)**months - 1) / monthly_rate)
    
    return f"Based on a {annual_return_rate}% return, your forecast after {years} years is {fv:,.2f}."
