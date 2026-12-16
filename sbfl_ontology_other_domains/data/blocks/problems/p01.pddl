(define (problem blocks-1) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b4) (clear b0) (on b5 b4) (on b0 b5) (ontable b1) (clear b6) (on b6 b1) (ontable b3) (clear b2) (on b2 b3))
 (:goal (and (on b0 b5) (on b1 b3) (on b4 b1))))
