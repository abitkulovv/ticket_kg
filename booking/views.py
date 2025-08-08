import uuid
from django.shortcuts import HttpResponseRedirect, render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse
from staff.models import *
from datetime import datetime, date ,time, timezone
from django.views.generic.list import ListView
from accounts.views import is_user, user_login_required
from django.contrib.auth.decorators import (user_passes_test)
from .models import *
from django.utils.timezone import now

from django.core.mail import EmailMessage
from django.conf import settings



def home(request):
    movies = film.objects.filter().values_list('id','movie_name','url', named=True)
    banners = banner.objects.filter().select_related().values_list('movie__id','movie__movie_name','url', named=True)
    return render(request, "index.html", context={'films': movies,'banners':banners})

def movie_detail(request, id):
    context = {}
    context['film'] = film.objects.get(id=id) 
    context ['showtimes'] = show.objects.filter(movie=id,end_date__gte=date.today()).all().values_list('id','showtime',named=True)
    return render(request, "movie_detail.html", context)

@user_passes_test(user_login_required, login_url='/accounts/usersignin')
def show_select(request):
    if(request.method == "GET" and len(request.GET)!=0):
        
        date = request.GET['date']
        shows = show.objects.filter(end_date__gte=date, start_date__lte=date).select_related('movie_id','movie__url','movie__movie_name').order_by('movie_id','showtime').values_list('id','price','showtime','movie','movie__url','movie__movie_name',named=True)
        res_dict = {}
        
        for s in shows:
            if(s[5] not in res_dict.keys()): 
                res_dict[s[5]]={'url':s[4],'price':s[1], 'showtimes':{s[0]:s[2]}, 'movieid':s[3]}
            else: 
                res_dict[s[5]]['showtimes'][s[0]]=s[2]            
        
    return render(request,"show_selection.html",context = {'films':res_dict,'date':date,'shows':shows})


def bookedseats(request):
    if request.method == 'GET':
           show_id = request.GET['show_id']
           show_date = request.GET['show_date']
           seats = booking.objects.filter(show=show_id,show_date=show_date).values('seat_num')
           booked = ""
           for s in seats:
            booked+=s['seat_num']+","
           return HttpResponse(booked[:-1])
    else:
           return HttpResponse("Request method is not a GET")


def sendEmail(request, message):
    user_email = request.user.email

    email = EmailMessage(
        'Tickets Confirmation Email',
        message,
        settings.EMAIL_HOST_USER,
        [user_email],
    )

    email.fail_silently = False
    email.send()
    return True




def checkout(request):
    if request.method == "POST":
        try:
            show_date_str = request.POST['showdate']
            seats = request.POST['seats']
            show_id = int(request.POST['showid'])

            show_date = datetime.strptime(show_date_str, "%Y-%m-%d").date()
            seat_list = [s.strip() for s in seats.split(',') if s.strip()]
            num_seats = len(seat_list)
        except (KeyError, ValueError):
            error_msg = "Invalid data submitted. Please check the form and try again."
            return render(request, "checkout.html", {"error": error_msg})

        show_obj = get_object_or_404(show, id=show_id)
        total_price = show_obj.price * num_seats

        booking_code = uuid.uuid4().hex[:10].upper()

        booking.objects.create(
            booking_code=booking_code,
            user=request.user,
            show=show_obj,
            show_date=show_date,
            booked_date=now(),
            seat_num=",".join(seat_list),
            num_seats=num_seats,
            total=total_price
        )

        movie = show_obj.movie

        message = (
            f"Hello, {request.user.username}!\n\n"
            f"Your booking has been successfully confirmed for the movie "
            f"\"{show_obj.movie.movie_name}\".\n"
            f"Date: {show_date.strftime('%d.%m.%Y')}\n"
            f"Time: {show_obj.showtime.strftime('%H:%M')}\n"
            f"Seats: {', '.join(seat_list)}\n"
            f"Total amount: {total_price} $\n"
            f"Booking code: {booking_code}\n\n"
            f"Please present this booking code at the entrance.\n"
            f"Thank you for choosing our service and enjoy the show!"
        )

        sendEmail(request, message)

        context = {
            "film": movie,
            "show": show_obj,
            "seats": seat_list,
            "total": total_price,
            "code": booking_code,
            "date": show_date,
        }

        return render(request, "checkout.html", context)

    return redirect("home")

@user_passes_test(user_login_required, login_url='/accounts/usersignin')
def userbookings(request):
    msg=""
    if(request.method == "GET" and len(request.GET)!=0):
        msg = request.GET['ack']

    booking_table = booking.objects.filter(user=request.user).select_related().order_by('-booked_date').values_list('id','show_date','booked_date','show__movie__movie_name','show__movie__url','show__showtime','total','seat_num',named=True)
    
    context = {
        'data':booking_table,
        'msg':msg
    }
    return render(request,"bookings.html", context)

@user_passes_test(user_login_required, login_url='/accounts/usersignin')
def cancelbooking(request, id):
    bobj =  booking.objects.get(id=id)
    message = (
    f"\nYour tickets are successfully cancelled. Here are the details:\n"
    f"Show info: {bobj.show}\n"
    f"Show date: {bobj.show_date}\n"
    f"Seats: {bobj.seat_num}\n\n"
    "Thank you,\nTicket.kg"
)
    bobj.delete()
    sendEmail(request,message)
    
    return HttpResponseRedirect("/mybookings")