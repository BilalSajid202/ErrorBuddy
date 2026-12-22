import errorbuddy

try:
    int("three")
except ValueError as error:
    errorbuddy.explain(error, show_source=False)
