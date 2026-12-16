(define (problem blocks-30) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b2) (clear b3) (on b1 b2) (on b3 b1) (ontable b4) (clear b4) (ontable b5) (clear b0) (on b0 b5) (ontable b6) (clear b6))
 (:goal (and (on b2 b6))))
