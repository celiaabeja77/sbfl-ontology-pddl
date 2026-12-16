(define (problem depot-38) (:domain depot)
 (:objects depot0 - depot distributor0 - distributor truck0 - truck crate0 crate1 crate2 - crate pallet0 pallet1 - pallet hoist0 hoist1 - hoist)
 (:init (at truck0 distributor0) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 distributor0) (at hoist1 distributor0) (available hoist1) (at crate0 depot0) (on crate0 pallet0) (at crate1 distributor0) (on crate1 pallet1) (at crate2 depot0) (on crate2 crate0) (clear crate2) (clear crate1))
 (:goal (and (on crate1 crate2) (on crate0 pallet0) (on crate2 pallet1))))
