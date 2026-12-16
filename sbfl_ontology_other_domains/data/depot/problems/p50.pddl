(define (problem depot-50) (:domain depot)
 (:objects depot0 - depot distributor0 distributor1 - distributor truck0 truck1 - truck crate0 - crate pallet0 pallet1 pallet2 - pallet hoist0 hoist1 hoist2 - hoist)
 (:init (at truck0 distributor0) (at truck1 distributor1) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 distributor0) (at hoist1 distributor0) (available hoist1) (at pallet2 distributor1) (at hoist2 distributor1) (available hoist2) (at crate0 depot0) (on crate0 pallet0) (clear crate0) (clear pallet1) (clear pallet2))
 (:goal (and (on crate0 pallet2))))
