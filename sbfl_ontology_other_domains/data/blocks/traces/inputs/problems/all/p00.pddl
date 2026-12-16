(define (problem blocks-0) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b3) (clear b2) (on b2 b3) (ontable b1) (clear b4) (on b5 b1) (on b4 b5) (ontable b0) (clear b0) (ontable b6) (clear b6))
 (:goal (and (on b0 b1))))
