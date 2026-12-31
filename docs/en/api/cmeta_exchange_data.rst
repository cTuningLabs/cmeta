cmeta.exchange_data module
==========================

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.

What of a file is DATA: the question that `cx repo exchange` (cmeta.exchange) asks of every file before it goes from one
copy of a repository into the other one.

THE LIST SAYS WHAT IS LET IN, not what is kept out. A list of what runs is never complete - a notebook, a page, a build
file, a model that is a pickle, the settings of a tool that nobody thought of -, and what it forgets comes in without a
word. So a file is data where its name says one of the known kinds of plain data (PLAIN_ENDINGS, PLAIN_NAMES) AND nothing
in it, as far as that kind can be looked into, says otherwise. Everything else is said and left until a person takes it on
a word (`--take_code`). What is held without need costs one look; what comes in without a look costs more.

WHAT IS LOOKED INTO: a YAML or JSON file (the lines that say what runs, against the version that the other side has), a
picture in SVG, a page of text, a PDF, an office document, an array of numbers. It is a look at a file that a person did
not check, and no proof: a program that opens a file can have a fault of its own.

A SEALED file is asked by its plain name and - where the key of the repository opens it - by its content. Without the key
its content cannot be looked into: `looked_into` says for which files that matters, and the report names them.

Standard library only (PyYAML, as everywhere in the engine).

Functions
---------

.. autofunction:: cmeta.exchange_data.by_name

.. autofunction:: cmeta.exchange_data.code_in

.. autofunction:: cmeta.exchange_data.digits_of_values

.. autofunction:: cmeta.exchange_data.looked_into

.. autofunction:: cmeta.exchange_data.parsed

.. autofunction:: cmeta.exchange_data.plain_name

.. autofunction:: cmeta.exchange_data.words_in

Constants
---------

.. autodata:: cmeta.exchange_data.ACTIVE_OFFICE

.. autodata:: cmeta.exchange_data.CODE_STARTS

.. autodata:: cmeta.exchange_data.FIRST

.. autodata:: cmeta.exchange_data.MOST

.. autodata:: cmeta.exchange_data.NODES

.. autodata:: cmeta.exchange_data.OF_ONE

.. autodata:: cmeta.exchange_data.STRUCTURED
