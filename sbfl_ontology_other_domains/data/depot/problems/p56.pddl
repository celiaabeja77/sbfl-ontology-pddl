(define (problem depot-56) (:domain depot)
 (:objects depot0 - depot distributor0 distributor1 - distributor truck0 - truck crate0 crate1 - crate pallet0 pallet1 pallet2 - pallet hoist0 hoist1 hoist2 - hoist)
 (:init (at truck0 depot0) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 distributor0) (at hoist1 distributor0) (available hoist1) (at pallet2 distributor1) (at hoist2 distributor1) (available hoist2) (at crate0 distributor1) (on crate0 pallet2) (at crate1 depot0) (on crate1 pallet0) (clear crate1) (clear pallet1) (clear crate0))
 (:goal (and (on crate0 pallet1))))
