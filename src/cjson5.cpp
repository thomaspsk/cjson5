#ifndef RUNNING_MAIN
#include <Python.h>
#endif

#include <iostream>
#include <vector>
#include <stack>
#include <stdexcept>

using namespace std;

enum states {
    _initial,
    _comment,
    _lineComment,
    _blockComment,
    _possibleEndBlockComment,
    _openDict,
    _closeDict,
    _openList,
    _closeList,
    _openDoubleQuotedKey,
    _doubleQuotedKey,
    _closeDoubleQuotedKey,
    _openSingleQuotedKey,
    _singleQuotedKey,
    _closeSingleQuotedKey,
    _openUnquotedKey,
    _closeUnquotedKey,
    _keyValueSeparator,
    _openDoubleQuotedValue,
    _doubleQuotedValue,
    _closeDoubleQuotedValue,
    _openSingleQuotedValue,
    _singleQuotedValue,
    _closeSingleQuotedValue,
    _trailingComma,
};

bool isAlpha(char c) {
    if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'))
        return true;
    return false;
}

bool isNumeric(char c) {
    if (c >= '0' && c <= '9')
        return true;
    return false;
}

bool isAlphanumeric(char c) {
    if (isAlpha(c) || isNumeric(c))
        return true;
    return false;
}

bool isWhitespace(char c) {
    if (c == ' ' || c == '\t' || c == '\n' || c == '\r')
        return true;
    return false;
}

states stateInitial(char c, states currentState, string *output, stack<states> *stateStack) {
    if (isWhitespace(c)) {
        return currentState;
    } else if (c == '/') {
        return _comment;
    } else if (c == '{') {
        output->push_back(c);
        stateStack->push(_openDict);
        return _openDict;
    } else if (c == '[') {
        output->push_back(c);
        stateStack->push(_openList);
        return _openList;
    } else {
        throw runtime_error("stateInitial");
    }
}

states stateComment(char c, states currentState, string *output, stack<states> *stateStack) {
    if (c == '/') {
        stateStack->push(_lineComment);
        return _lineComment;
    } else if (c == '*') {
        stateStack->push(_blockComment);
        return _blockComment;
    } else {
        throw runtime_error("stateComment");
    }
}

states stateLineComment(char c, states currentState, string *output, stack<states> *stateStack) {
    if (c != '\n') {
        return currentState;
    }
    stateStack->pop();
    return stateStack->top();
}

states stateBlockComment(char c, states currentState, string *output, stack<states> *stateStack) {
    if (c != '*') {
        return currentState;
    }
    stateStack->push(_possibleEndBlockComment);
    return _possibleEndBlockComment;
}

states statePossibleEndBlockComment(char c, states currentState, string *output, stack<states> *stateStack) {
    if (c == '/') {
        stateStack->pop();
        stateStack->pop();
        return stateStack->top();
    }
    stateStack->pop();
    return stateStack->top(); // Back to _blockComment
}

states stateOpenDict(char c, states currentState, string *output, stack<states> *stateStack) {
    if (isWhitespace(c)) {
        return currentState;
    } else if (c == '}') {
        output->push_back(c);
        stateStack->push(_closeDict);
        return _closeDict;
    } else if (c == '/') {
        return _comment;
    } else if (c == '"') {
        stateStack->push(_openDoubleQuotedKey);
        output->push_back(c);
        return _openDoubleQuotedKey;
    } else if (c == '\'') {
        stateStack->push(_openSingleQuotedKey);
        output->push_back('"');
        return _openSingleQuotedKey;
    } else if (isAlphanumeric(c)) {
        stateStack->push(_openUnquotedKey);
        output->push_back('"');
        output->push_back(c);
        return _openUnquotedKey;
    } else {
        throw runtime_error("stateOpenDict");
    }
}

states stateCloseDict(char c, states currentState, string *output, stack<states> *stateStack) {
    if (isWhitespace(c)) {
        return currentState;
    } else if (c == ',') {
        stateStack->push(_trailingComma);
        return _trailingComma;
    } else if (c == ']') {
        stateStack->push(_closeList);
        stateStack->pop();
        output->push_back(']');
        return _closeList;
    } else if (c == '}') {
        stateStack->push(_closeDict);
        stateStack->pop();
        output->push_back('}');
        return _closeList;
    }
    // TODO: More
    throw runtime_error("stateCloseDict");
}

states stateOpenList(char c, states currentState, string *output, stack<states> *stateStack) {
    if (isWhitespace(c)) {
        return currentState;
    } else if (c == ']') {
        output->push_back(c);
        stateStack->pop();
        return _closeList;
    } else if (c == '/') {
        return _comment;
    } else if (c == '[') {
        output->push_back(c);
        stateStack->push(_openList);
        return _openList;
    } else if (c == '{') {
        output->push_back(c);
        stateStack->push(_openDict);
        return _openDict;
    }
    // TODO: So much more
    throw runtime_error("stateOpenList");
}

states stateCloseList(char c, states currentState, string *output, stack<states> *stateStack) {
    if (isWhitespace(c)) {
        return currentState;
    } else if (c == ',') {
        stateStack->push(_trailingComma);
        return _trailingComma;
    } else if (c == ']') {
        stateStack->push(_closeList);
        stateStack->pop();
        output->push_back(']');
        return _closeList;
    } else if (c == '}') {
        stateStack->push(_closeDict);
        stateStack->pop();
        output->push_back('}');
        return _closeList;
    }
    // TODO: More
    throw runtime_error("stateCloseList");
}

states stateOpenDoubleQuotedKey(char c, states currentState, string *output, stack<states> *stateStack) {
    if (isAlphanumeric(c)) {
        output->push_back(c);
        return _doubleQuotedKey;
    } else if (c == '"') {
        stateStack->pop();
        output->push_back(c);
        return _closeDoubleQuotedKey;
    } else {
        throw runtime_error("stateOpenDoubleQuotedKey");
    }
}

states stateDoubleQuotedKey(char c, states currentState, string *output, stack<states> *stateStack) {
    if (c == '"') {
        output->push_back(c);
        stateStack->pop();
        return _closeDoubleQuotedKey;
    } else if (isAlphanumeric(c)) {
        output->push_back(c);
        return currentState;
    }
    throw runtime_error("stateDoubleQuotedKey");
}

states stateCloseDoubleQuotedKey(char c, states currentState, string *output, stack<states> *stateStack) {
    if (isWhitespace(c)) {
        return currentState;
    } else if (c == ':') {
        stateStack->push(_keyValueSeparator);
        output->push_back(':');
        return _keyValueSeparator;
    } else {
        throw runtime_error("stateCloseDoubleQuotedKey");
    }
}

states stateOpenSingleQuotedKey(
        char c,
        states currentState,
        string *output,
        stack<states> *stateStack
        ) {
    if (isAlphanumeric(c)) {
        output->push_back(c);
        return _singleQuotedKey;
    } else if (c == '\'') {
        stateStack->pop();
        output->push_back('"');
        return _closeSingleQuotedKey;
    } else {
        throw runtime_error("stateOpenSingleQuotedKey");
    }
}

states stateSingleQuotedKey(char c, states currentState, string *output, stack<states> *stateStack) {
    if (c == '\'') {
        output->push_back('"');
        stateStack->pop();
        return _closeSingleQuotedKey;
    } else if (isAlphanumeric(c)) {
        output->push_back(c);
        return currentState;
    }
    throw runtime_error("stateSingleQuotedKey");
}

states stateCloseSingleQuotedKey(char c, states currentState, string *output, stack<states> *stateStack) {
    if (isWhitespace(c)) {
        return currentState;
    } else if (c == ':') {
        stateStack->push(_keyValueSeparator);
        output->push_back(':');
        return _keyValueSeparator;
    } else {
        throw runtime_error("stateCloseSingleQuotedKey");
    }
}

states stateUnquotedKey(char c, states currentState, string *output, stack<states> *stateStack) {
    if (isAlphanumeric(c)) {
        output->push_back(c);
        return currentState;
    } else if (isWhitespace(c)) {
        stateStack->pop();
        output->push_back('"');
        return _closeUnquotedKey;
    } else if (c == ':') {
        stateStack->pop();
        output->push_back('"');
        output->push_back(':');
        return _keyValueSeparator;
    } else {
        throw runtime_error("stateUnquotedKey");
    }
}

states stateTrailingComma(char c, states currentState, string *output, stack<states> *stateStack) {
    if (isWhitespace(c)) {
        return currentState;
    } else if (c == '{') {
        output->push_back(',');
        output->push_back('{');
        stateStack->push(_openDict);
        return _openDict;
    } else if (c == '[') {
        output->push_back(',');
        output->push_back('[');
        stateStack->push(_openList);
        return _openList;
    } else if (c == '}') {
        output->push_back('}');
        stateStack->pop();
        return _closeDict;
    } else if (c == ']') {
        output->push_back(']');
        stateStack->pop();
        return _closeList;
    } else if (isAlphanumeric(c)) {

    } else if (c == '"') {
        output->push_back(',');
        stateStack->pop();
        if (stateStack->top() == _openDict) {
            output->push_back('"');
            stateStack->push(_openDoubleQuotedKey);
            return _openDoubleQuotedKey;
        } else if (stateStack->top() == _openList) {
            output->push_back('"');
            stateStack->push(_openDoubleQuotedValue);
            return _openDoubleQuotedValue;
        } else {
            throw runtime_error("stateTrailingComma");
        }
    } else if (c == '\'') {
        output->push_back(',');
        stateStack->pop();
        if (stateStack->top() == _openDict) {
            output->push_back('"');
            stateStack->push(_openSingleQuotedKey);
            return _openSingleQuotedKey;
        } else if (stateStack->top() == _openList) {
            output->push_back('"');
            stateStack->push(_openSingleQuotedValue);
            return _openSingleQuotedValue;
        } else {
            throw runtime_error("stateTrailingComma");
        }
    }
}

string parseJSON5(char *s) {
    enum states state = _initial;
    string output = "";
    stack<states> stateStack; //  Only states that we can return to should be pushed. ex: dict, list, comments, str
    stateStack.push(state);
    PyObject *d = PyDict_New();
    stack<PyObject> objectStack;
    objectStack.push(*d);
    for (unsigned long i = 0; i < strlen(s); ++i) {
        char c = s[i];
        if (state == _initial) {
            state = stateInitial(c, state, &output, &stateStack);
        } else if (state == _comment) {
            state = stateComment(c, state, &output, &stateStack);
        } else if (state == _lineComment) {
            state = stateLineComment(c, state, &output, &stateStack);
        } else if (state == _blockComment) {
            state = stateBlockComment(c, state, &output, &stateStack);
        } else if (state == _possibleEndBlockComment) {
            state = statePossibleEndBlockComment(c, state, &output, &stateStack);
        } else if (state == _openDict) {
            state = stateOpenDict(c, state, &output, &stateStack);
        } else if (state == _closeDict) {
            state = stateCloseDict(c, state, &output, &stateStack);
        } else if (state == _openList) {
            state = stateOpenList(c, state, &output, &stateStack);
        } else if (state == _closeList) {
            state = stateCloseList(c, state, &output, &stateStack);
        } else if (state == _openDoubleQuotedKey) {
            state = stateOpenDoubleQuotedKey(c, state, &output, &stateStack);
        } else if (state == _doubleQuotedKey) {
            state = stateDoubleQuotedKey(c, state, &output, &stateStack);
        } else if (state == _closeDoubleQuotedKey) {
            state = stateCloseDoubleQuotedKey(c, state, &output, &stateStack);
        } else if (state == _openSingleQuotedKey) {
            state = stateOpenSingleQuotedKey(c, state, &output, &stateStack);
        } else if (state == _singleQuotedKey) {
            state = stateSingleQuotedKey(c, state, &output, &stateStack);
        } else if (state == _closeSingleQuotedKey) {
            state = stateCloseSingleQuotedKey(c, state, &output, &stateStack);
        } else if (state == _openUnquotedKey) {
            if (isAlphanumeric(c)) {
                output.push_back(c);
                continue;
            } else if (isWhitespace(c)) {
                state = _closeUnquotedKey;
                stateStack.push(state);
                output.push_back('"');
                continue;
            } else if (c == ':') {
                state = _keyValueSeparator;
                stateStack.push(state);
                output.push_back('"');
                output.push_back(':');
                continue;
            } else {
                throw runtime_error("_openUnquotedKey");
            }
        } else if (state == _closeUnquotedKey) {
            if (isWhitespace(c)) {
                continue;
            } else if (c == ':') {
                state = _keyValueSeparator;
                stateStack.push(state);
                output.push_back(':');
            } else {
                throw runtime_error("_closeUnquotedKey");
            }
        } else if (state == _keyValueSeparator) {
            if (isWhitespace(c)) {
                continue;
            } else if (isNumeric(c)) {
                // TODO: Support all the value types
            } else if (c == '/') {
                state = _comment;
                continue;
            } else if (c == '"') {
                state = _openDoubleQuotedValue;
                stateStack.push(state);
                output.push_back(c);
                continue;
            } else if (c == '\'') {
                state = _openSingleQuotedValue;
                stateStack.push(state);
                output.push_back('"');
                continue;
            } else if (c == '{') {
                state = _openDict;
                output.push_back(c);
                stateStack.push(state);
                continue;
            } else if (c == '[') {
                state = _openList;
                output.push_back(c);
                stateStack.push(state);
                continue;
            } else {
                throw runtime_error("_keyValueSeparator");
            }
        } else if (state == _openDoubleQuotedValue) {
            if (isAlphanumeric(c)) {
                output.push_back(c);
                continue;
            } else if (c == '"') {
                state = _closeDoubleQuotedValue;
                stateStack.pop();
                output.push_back(c);
            } else {
                throw runtime_error("_openDoubleQuotedValue");
            }
        } else if (state == _closeDoubleQuotedValue) {
            if (isWhitespace(c)) {
                continue;
            } else if (c == ',') {
                state = _trailingComma;
                stateStack.push(state);
            } else {
                throw runtime_error("_closeDoubleQuotedValue");
            }
        } else if (state == _trailingComma) {
            state = stateTrailingComma(c, state, &output, &stateStack);
        }
    }

    return output;
}

#ifndef RUNNING_MAIN
static PyObject *method_cjson5Loads(PyObject *self, PyObject *args) {
    char *s;
    int bytes_copied = 1;

    /* Parse arguments */
    if(!PyArg_ParseTuple(args, "s", &s)) {
        return NULL;
    }

    string output = parseJSON5(s);
    const char *c_output = output.c_str();

    cout << c_output << endl;

    return Py_BuildValue("s", c_output);
}

static PyObject *method_cjson5Dumps(PyObject *self, PyObject *args) {
    return PyUnicode_FromString("potato");
}

static PyMethodDef cjson5Methods[] = {
        {"loads", method_cjson5Loads, METH_VARARGS, "Takes a JSON5 string and converts it into a python dict or list"},
        {"dumps", method_cjson5Dumps, METH_VARARGS, "Takes a JSON serializable python object and converts it into a string"},
        {NULL, NULL, 0, NULL}
};


static struct PyModuleDef fcjson5module = {
        PyModuleDef_HEAD_INIT,
        "cjson5",
        "C++ implementation of a JSON5 serializer/deserializer",
        -1,
        cjson5Methods
};

PyMODINIT_FUNC PyInit_cjson5(void) {
    return PyModule_Create(&fcjson5module);
}
#endif

int main(int argc, char* argv[]) {
    // TODO: Use a proper unit testing library
    char json[] = "// This is a line comment!\n"
                  "/*\n"
                  "    Block comment!\n"
                  "*/\n"
                  "{\n"
                  "\n"
                  "}";
    string output = parseJSON5(json);
    cout << output << endl;

    return 0;
}
