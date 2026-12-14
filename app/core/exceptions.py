# Need to make base app exception more functional (add user message or something)
class AppException(Exception):
    pass


# Need to add other business logic/app logic exceptions
class UserNotFoundException(AppException):
    pass


# Need to add fixed exceptions of LLM API Provider
