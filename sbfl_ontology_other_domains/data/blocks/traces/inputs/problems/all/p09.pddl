(define (problem blocks-9) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b6) (clear b1) (on b3 b6) (on b2 b3) (on b1 b2) (ontable b0) (clear b0) (ontable b4) (clear b4) (ontable b5) (clear b5))
 (:goal (and (on b5 b2) (on b4 b0) (on b2 b1))))
