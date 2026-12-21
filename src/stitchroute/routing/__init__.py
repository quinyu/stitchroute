"""Route planning (next milestone).

Will turn a :class:`~stitchroute.core.model.Project` into a
:class:`~stitchroute.core.route.Route` that passes
:func:`~stitchroute.core.invariants.validate_route`, minimising the integer
costs in :class:`~stitchroute.core.model.RouteSettings`. Headless.
"""
