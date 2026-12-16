(define (problem depot-3) (:domain depot)
 (:objects depot0 - depot distributor0 distributor1 - distributor truck0 - truck crate0 crate1 crate2 crate3 - crate pallet0 pallet1 pallet2 - pallet hoist0 hoist1 hoist2 - hoist)
 (:init (at truck0 distributor1) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 distributor0) (at hoist1 distributor0) (available hoist1) (at pallet2 distributor1) (at hoist2 distributor1) (available hoist2) (at crate0 depot0) (on crate0 pallet0) (at crate1 depot0) (on crate1 crate0) (at crate2 distributor1) (on crate2 pallet2) (at crate3 depot0) (on crate3 crate1) (clear crate3) (clear pallet1) (clear crate2))
 (:goal (and (on crate2 pallet2) (on crate1 pallet0) (on crate3 crate0) (on crate0 pallet1))))
