.. Copyright NTESS. See COPYRIGHT file for details.

   SPDX-License-Identifier: MIT

.. _configuration-sections:

Configuration settings
======================

General configuration settings
------------------------------

.. code-block:: yaml

  debug: false  # (bool)
  log_level: "INFO"  # (str)
  no_pager: false  # (bool)

The ``no_pager`` key disables paging of console output (``status``, ``info``,
``find``, ``log``, and the HPC batch log).  It can also be set with the global
``-P``/``--no-pager`` command-line flag or the ``CANARY_NO_PAGER`` environment
variable.  Paging is always skipped automatically when standard output is not a
terminal, so piped and redirected output is never paged.

plugins
-------

Plugins to load

.. code-block:: yaml

   plugins: []  # (list of str)

timeout
-------

Set test timeouts based on :ref:`keywords<directive-keywords>`.  The ``fast`` and ``long`` timeouts are applied to tests having ``fast`` or ``long`` :ref:`keywords<directive-keywords>`, otherwise the ``default`` timeout is applied.

.. code-block:: yaml

  timeout:
    fast: T  # (number or str) default: 30s
    long: T  # (number or str) default: 10m
    default: T  # (number or str) default: 5m

.. note::

  Users can specify custom timeouts associated with keywords by adding them to the ``test:timeout`` configuration. For instance, to set a timeout of 1 second for tests labeled with the ``unit_test`` keyword, simply define the ``test:timeout:unit_test`` setting as follows:

  .. code-block:: yaml

     timeout:
       unit_test: 1s

  The same can be accomplished on the command line: ``canary -c test:timeout:unit_test:1s ...``.

environment
-----------

Modify environment variables.

.. code-block:: yaml

   environment:
     set:
       var: value # (str) environment variables to set for the test session
     unset:
     - var # (str) environment variables to unset for the test session
     prepend-path:
       PATHNAME: value # (str) prepend value to path variable PATHNAME
     append-path:
       PATHNAME: value # (str) append value to path variable PATHNAME

workspace
---------

.. code-block:: yaml

   workspace:
     view: TestResults

.. _configuration-workspace-view:

Workspace view options
~~~~~~~~~~~~~~~~~~~~~~

The view controls how ``TestResults/`` is populated after each run:

.. code-block:: yaml

   workspace:
     view:
       name: TestResults    # Directory name for the results view
       mode: symlink        # How result files are placed: symlink, hardlink, or copy
       when: always         # When to update the view: always, never, or on_failure
       only: all            # Which results to include: all, failed, or passed

- ``name`` — the directory name for the results view (default: ``TestResults``)
- ``mode`` — ``symlink`` (default, fastest), ``hardlink`` (avoids broken links on
  delete), or ``copy`` (full copy, safe for archiving)
- ``when`` — ``always`` (default), ``never`` (disable view creation), or
  ``on_failure`` (only write failed results)
- ``only`` — ``all`` (default), ``failed`` (write only failed job results), or
  ``passed`` (write only passing job results)


run
---

.. code-block:: yaml

   run:
     default_tag: ':all:'
     timeout:
       str: T
     cache:
       dir: null  # (str or null) explicit path to the job result cache directory

The ``run.cache.dir`` setting specifies an explicit directory for the per-job result cache (used for
runtime history and staleness detection).  When set, it takes precedence over automatic workspace
discovery.  The full resolution order is:

1. ``CANARY_CACHE_DIR`` environment variable
2. ``run.cache.dir`` configuration key
3. Walk up the directory tree from the workspace for a ``WORKSPACE.TAG`` sentinel, then use
   ``<dir>/cache``
4. Fall back to ``.canary/cache`` relative to the current directory

This is primarily useful when multiple workspaces or HPC batch jobs share a single cache directory
on a network filesystem.  See :ref:`basics-runtimes` for details on cache locking and concurrent
access.

exec_prefix
-----------

.. code-block:: yaml

   exec_prefix: /dev/shm/$USER  # (str or null) execute jobs below this path

``exec_prefix`` executes each job below the given path (for example a node-local RAM disk
or a burst buffer) and copies its results back to the session directory when the session
finishes.  ``--exec-prefix`` sets it for one run and ``CANARY_EXEC_PREFIX`` overrides the
configuration files.  Environment variables in it are expanded where the jobs run, so
``'$SLURM_JOB_ID'`` resolves in the batch.  Under ``canary hpc run`` the jobs run in the
batches: the parent keeps the setting under ``hpc:exec_prefix``, and each batch's
configuration puts it back.  ``canary flux run`` likewise keeps it under
``flux:exec_prefix`` for the ``canary flux exec`` processes that run its jobs.  A job run on
its own with ``canary exec`` runs below the prefix too, and is copied back when it finishes.

history
-------

Whether runs read and write the job history (the per-job runtimes used to estimate
job durations):

.. code-block:: yaml

   history:
     mode: rw  # none (no access), r (read only), w (write only), or rw (default)

``--history-mode`` sets it for one run, and the ``CANARY_HISTORY_MODE`` environment
variable (or ``CANARY_DISABLE_HISTORY=1``, for ``none``) overrides the configuration
files.

resource_pool
-------------

The resource pool, in the shape a ``--resource-pool-file`` holds.  When the section
defines ``nodes``, that is the pool; otherwise canary detects it (or a plugin, such as an
HPC backend, supplies it).  ``additional_properties:modifiers`` adjusts whichever pool
results:

.. code-block:: yaml

   resource_pool:
     allow_multinode: false
     nodes:
     - id: node-0
       resources:
         cpus: [{id: "0", slots: 1}, {id: "1", slots: 1}]
     additional_properties:
       modifiers:
         gpus: 2                   # TYPE: N instances of TYPE on each node
         nodes: 2                  # the number of nodes
         slots_per_cpus: 2         # slots_per_TYPE: N slots on each instance of TYPE
         oversubscribe: {cpus: 2}  # the same as slots_per_TYPE
         enable_hyperthreads: true # count hyperthreads (logical CPUs) when detecting CPUs

``--resource-pool-file FILE`` sets the pool for one invocation, and ``-r TYPE=N``,
``--oversubscribe TYPE=N`` and ``--enable-hyperthreads`` set the modifiers, as ``-c
resource_pool:cpus:8`` does: a key other than ``nodes``, ``allow_multinode`` and
``additional_properties`` is a modifier.  A source that defines ``nodes`` replaces the pool of the
sources below it, keeping their modifiers.  Building the pool applies the modifiers once
and records them in the pool's ``applied_modifiers``.  A ``-c`` value given when a
workspace is created is not stored in the workspace's configuration.  An HPC backend
defines the pool itself, so ``canary hpc run`` refuses a configured pool and modifiers,
from wherever they come.
