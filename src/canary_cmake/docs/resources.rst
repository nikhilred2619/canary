.. Copyright NTESS. See COPYRIGHT file for details.

   SPDX-License-Identifier: MIT

Resource Groups
===============

Resource Group Support
----------------------

Canary maps CTest ``RESOURCE_GROUPS`` to its resource pool system:

.. code-block:: cmake

   add_test(my_test "my_program")
   set_tests_properties(my_test PROPERTIES RESOURCE_GROUPS "2,gpus:1")

This creates two resource groups, each needing one slot of a GPU.

Resource Group Format
~~~~~~~~~~~~~~~~~~~~~

CTest resource groups use the format:

.. code-block:: console

   RESOURCE_GROUPS "[<count>,]<type>:<slots>[,<type>:<slots>...][;<group>...]"

Groups are separated by ``;``.  An optional leading ``<count>`` repeats a group that many
times.  Examples:

- ``"2,gpus:1"`` - two groups, each with 1 slot of a GPU
- ``"gpus:1,gpus:1"`` - one group with 1 slot on each of 2 different GPUs
- ``"gpus:2;gpus:1"`` - two groups: 2 slots of a GPU, and 1 slot of a GPU

Resource Group Variables
------------------------

Canary sets environment variables for resource groups:

+------------------------------------+--------------------------------------------------+
| Variable                           | Description                                      |
+====================================+==================================================+
| ``CTEST_RESOURCE_GROUP_COUNT``    | Number of resource groups                         |
+------------------------------------+--------------------------------------------------+
| ``CTEST_RESOURCE_GROUP_<N>``      | Resource types in group N                         |
+------------------------------------+--------------------------------------------------+
| ``CTEST_RESOURCE_GROUP_<N>_<TYPE>``| Resource specifications for type in group N      |
+------------------------------------+--------------------------------------------------+

Example
~~~~~~~

For ``RESOURCE_GROUPS "2,gpus:1"``:

- ``CTEST_RESOURCE_GROUP_COUNT="2"``
- ``CTEST_RESOURCE_GROUP_0="gpus"`` and ``CTEST_RESOURCE_GROUP_1="gpus"``
- ``CTEST_RESOURCE_GROUP_0_GPUS="id:<gpu_id>,slots:1"`` and likewise for group 1

``slots`` is the number of slots allocated to that group, as in CTest.

See the example in ``examples/ctest/resource_group_test_1.py``:

.. literalinclude:: examples/resource_group_test_1.py
   :language: python
   :caption: Resource Group Test Example

Resource Specification File
---------------------------

``--ctest-resource-spec-file FILE`` fills canary's resource pool from a `CTest resource
specification file
<https://cmake.org/cmake/help/latest/manual/ctest.1.html#resource-specification-file>`_:

.. code-block:: json

   {
     "version": {"major": 1, "minor": 0},
     "local": [
       {"gpus": [{"id": "0", "slots": 4}, {"id": "1", "slots": 4}]}
     ]
   }

``slots`` defaults to 1.  If the file lists no ``cpus``, canary adds the machine's CPUs.
Files written for earlier canary versions, with ``local`` as a single
``{"<type>": [...]}`` object and no ``version``, are still read.

Resource Allocation
-------------------

Canary allocates resources from the pool:

1. **Resource Discovery**: Canary discovers available resources
2. **Group Mapping**: Resource groups are mapped to pool resources
3. **Environment Setup**: Resource variables are set before test execution
4. **Validation**: Insufficient resources cause test failure

Limitations
~~~~~~~~~~~

- Resource group mapping has limitations with certain resource types
- GPU resource IDs are normalized (``NVIDIA:`` and ``AMD:`` prefixes removed)
- Resource allocation failures result in ``ValueError``

See Also
--------

- :doc:`overview` - Extension overview
- :doc:`ctest-properties` - Property reference
- :doc:`ctest-example` - Complete working example
