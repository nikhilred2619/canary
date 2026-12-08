.. Copyright NTESS. See COPYRIGHT file for details.

   SPDX-License-Identifier: MIT

.. _canary_hpc-resources:

Resource Pool Considerations
============================

When using the ``canary_hpc`` plugin in batched mode, the resource pool is constructed
automatically from the batch scheduler backend (via ``hpc_connect``).  ``canary hpc run``
refuses a pool it did not build:

* ``-r`` / ``--resource-pool`` / ``--resource-pool-file``
* a ``resource_pool`` the configuration defines

``--oversubscribe`` is allowed: it multiplies the slots of the backend's pool, and each
batch's pool is the first nodes of that pool, as many as the batch needs.  The scheduler
decides whether to accept batches that ask for more slots per node than it has.

.. note::

   Users who need control over the resource pool in HPC mode should configure it through
   ``hpc_connect``.  The resource pool that will be used for a given allocation can be inspected
   with ``canary hpc info`` before submitting.

For each batch job, ``canary`` constructs a per-batch resource pool based on the scheduler's
reported node count and per-node resource topology.  GPU resources discovered through ``hpc_connect``
are given a ``vendor: UNKNOWN`` property to allow vendor-agnostic allocation within batch scripts.

