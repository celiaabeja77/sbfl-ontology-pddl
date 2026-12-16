(define (problem depot-43) (:domain depot)
 (:objects depot0 depot1 - depot distributor0 distributor1 - distributor truck0 - truck crate0 crate1 crate2 - crate pallet0 pallet1 pallet2 pallet3 - pallet hoist0 hoist1 hoist2 hoist3 - hoist)
 (:init (at truck0 depot1) (at pallet0 depot0) (at hoist0 depot0) (available hoist0) (at pallet1 depot1) (at hoist1 depot1) (available hoist1) (at pallet2 distributor0) (at hoist2 distributor0) (available hoist2) (at pallet3 distributor1) (at hoist3 distributor1) (available hoist3) (at crate0 distributor0) (on crate0 pallet2) (at crate1 depot0) (on crate1 pallet0) (at crate2 depot0) (on crate2 crate1) (clear crate2) (clear pallet1) (clear crate0) (clear pallet3))
 (:goal (and (on crate1 pallet0) (on crate0 pallet1) (on crate2 crate1))))
