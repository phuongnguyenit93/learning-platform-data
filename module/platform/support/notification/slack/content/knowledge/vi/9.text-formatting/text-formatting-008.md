# Định dạng ngày giờ và múi giờ của người nhận

Thông báo Slack thường chứa thời điểm phát sinh sự cố, thời hạn xử lý, lịch triển khai hoặc thời gian khôi phục dịch vụ. Nếu ứng dụng Java/Spring gửi một chuỗi giờ cố định mà không nói rõ múi giờ, người nhận ở khu vực khác có thể hiểu sai thời điểm. Slack hỗ trợ cú pháp ngày giờ đặc biệt để hiển thị cùng một timestamp theo múi giờ của từng người xem.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, nên lưu thời điểm nghiệp vụ dưới dạng thời gian tuyệt đối (UTC/`Instant`), sau đó chọn cách hiển thị phù hợp: để Slack tự chuyển đổi theo múi giờ người nhận, hoặc định dạng rõ một múi giờ nghiệp vụ cố định khi mọi người cần dùng chung một mốc giờ.

## 1. Vì sao phải quan tâm múi giờ?

Một thời điểm như `2026-12-13 09:00` chưa đủ nghĩa nếu không biết đó là UTC, giờ Việt Nam hay giờ của máy chủ. Cùng một thời điểm tuyệt đối có thể hiển thị thành các giờ địa phương khác nhau. Ví dụ, `2026-12-13T02:00:00Z` tương ứng `09:00` tại `Asia/Ho_Chi_Minh` (UTC+07:00), trong khi người nhận ở một múi giờ khác sẽ thấy giờ địa phương của họ.

Ba khái niệm cần phân biệt:

- **Instant:** một thời điểm duy nhất trên dòng thời gian, thường được lưu hoặc truyền dưới dạng UTC.
- **Time zone:** quy tắc chuyển thời điểm sang giờ địa phương, ví dụ `Asia/Ho_Chi_Minh` hoặc `America/Los_Angeles`; quy tắc có thể bao gồm thay đổi giờ mùa hè.
- **Local date/time:** ngày và giờ hiển thị cho người xem trong múi giờ đã chọn. Bản thân giá trị này không xác định được một thời điểm tuyệt đối nếu thiếu múi giờ.

Không lưu một chuỗi như `09:00` làm nguồn dữ liệu duy nhất cho thời điểm sự cố. Hãy lưu `Instant` hoặc timestamp UTC, rồi định dạng khi gửi thông báo.

## 2. Dùng cú pháp ngày giờ của Slack

Trong message text có hỗ trợ Slack formatting, ngày giờ có thể được biểu diễn bằng cú pháp:

```text
<!date^timestamp^token_string|fallback_text>
```

Trong đó:

- `timestamp` là Unix timestamp tính bằng **giây** kể từ epoch `1970-01-01T00:00:00Z`.
- `token_string` quy định phần ngày giờ cần hiển thị, kết hợp các token và văn bản thường.
- `fallback_text` là chuỗi dễ đọc để dùng khi client không thể hiển thị cú pháp ngày giờ của Slack.

Ví dụ:

```text
Triển khai hoàn tất lúc <!date^1797129000^{date_short} lúc {time}|13 Dec 2026 02:30 UTC>
```

Slack nhận timestamp tuyệt đối và hiển thị ngày giờ theo múi giờ đã thiết lập của người đang xem thông điệp. Vì vậy, cùng một message có thể hiện giờ khác nhau với hai người nhận ở hai múi giờ khác nhau mà ứng dụng không cần gửi hai bản tin riêng.

`fallback_text` không đặt múi giờ cho Slack và không ép mọi người xem cùng một giờ địa phương. Đây chỉ là văn bản dự phòng. Nên ghi rõ múi giờ trong fallback, thường là UTC, để người dùng vẫn hiểu đúng khi cú pháp đặc biệt không được render.

## 3. Các token ngày giờ thường dùng

Slack hỗ trợ các token định dạng ngày giờ sau trong `token_string`:

| Token | Ý nghĩa hiển thị |
| --- | --- |
| `{date_num}` | Ngày dạng số, ví dụ `2026-12-13` |
| `{date}` | Ngày đầy đủ, gồm thứ, tháng, ngày và năm |
| `{date_short}` | Ngày ngắn, ví dụ `Dec 13, 2026` |
| `{date_long}` | Ngày dài, ví dụ `December 13, 2026` |
| `{date_pretty}` | Ngày thân thiện như `today`, `yesterday` hoặc ngày đầy đủ |
| `{date_short_pretty}` | Dạng ngắn thân thiện như `today`, `yesterday` hoặc ngày ngắn |
| `{date_long_pretty}` | Dạng dài thân thiện như `today`, `yesterday` hoặc ngày dài |
| `{time}` | Giờ và phút theo thiết lập hiển thị địa phương |
| `{time_secs}` | Giờ, phút và giây |
| `{weekday}` | Tên thứ trong tuần |
| `{ago}` | Khoảng thời gian tương đối, ví dụ `4 minutes ago` |

Có thể kết hợp nhiều token với văn bản để tạo câu tự nhiên:

```text
<!date^1797129000^{weekday}, {date_long} lúc {time}|Sunday, Dec 13, 2026 02:30 UTC>
<!date^1797129000^{date_short_pretty} · {time}|Dec 13, 2026 · 02:30 UTC>
<!date^1797129000^{date_num} {time_secs}|2026-12-13 02:30:00 UTC>
<!date^1797129000^{ago}|at 2026-12-13 02:30 UTC>
```

Chọn token theo mục đích. Cảnh báo vận hành thường cần ngày và giờ cụ thể; thông báo cập nhật gần đây có thể dùng `{ago}` để người nhận nhận biết mức độ mới của sự kiện. Không nên chỉ dùng `{ago}` cho lịch hẹn hoặc deadline vì người đọc vẫn cần biết mốc thời gian tuyệt đối.

## 4. Tạo Slack date token trong Java/Spring

Java `Instant` lưu thời điểm tuyệt đối. Dùng `getEpochSecond()` để tạo timestamp cho Slack. Không truyền `toEpochMilli()` trực tiếp vì giá trị đó tính bằng mili giây, lớn hơn đơn vị Slack mong đợi một nghìn lần.

```java
Instant occurredAt = incident.getOccurredAt();
long slackTimestamp = occurredAt.getEpochSecond();

String dateText = "Phát hiện lúc <!date^" + slackTimestamp
    + "^{date_short} {time}|"
    + occurredAt.toString()
    + ">";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("*:rotating_light: Sự cố payment-api*\n" + dateText)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Ví dụ trên dùng Slack message formatting trong trường `text`. Với Block Kit, đặt cú pháp này trong `mrkdwn` text object; `plain_text` không xử lý các token định dạng Slack. Tên lớp và builder cụ thể phụ thuộc phiên bản Slack Java SDK đang dùng.

Nên tạo hàm dùng chung để tránh ghép chuỗi không nhất quán:

```java
String slackDate(Instant instant, String tokenString, String fallback) {
    long epochSeconds = instant.getEpochSecond();
    return "<!date^" + epochSeconds + "^" + tokenString
        + "|" + fallback + ">";
}

String text = "Bắt đầu bảo trì: " + slackDate(
    maintenanceStart,
    "{date_long} lúc {time}",
    "2026-12-13 02:00 UTC"
);
```

Trong code production, cần kiểm soát `tokenString` và `fallback` từ template đáng tin cậy. Nếu nội dung fallback được lấy từ dữ liệu người dùng, hãy escape ký tự đặc biệt theo quy tắc Slack formatting để không làm hỏng cú pháp hoặc chèn nội dung ngoài ý muốn.

## 5. Hiển thị theo múi giờ của từng người nhận

Khi dùng Slack date token, Slack chuyển timestamp sang múi giờ địa phương mà từng người dùng đã thiết lập trong Slack. Đây là lựa chọn phù hợp khi channel có thành viên ở nhiều quốc gia hoặc nhiều khu vực. Ứng dụng chỉ gửi một timestamp tuyệt đối; Slack xử lý phần hiển thị cho từng người xem.

Ví dụ một cuộc họp incident bắt đầu tại cùng một thời điểm UTC. Người dùng ở Việt Nam có thể thấy `09:00`, còn người dùng ở một múi giờ khác thấy giờ địa phương tương ứng. Cả hai vẫn đang xem cùng một thời điểm, không phải hai lịch khác nhau.

Để cách hiển thị này hữu ích:

- Khuyến khích thành viên cấu hình đúng timezone trong tùy chọn Slack của họ.
- Dùng `{date}` hoặc `{date_short}` cùng `{time}` cho thời điểm quan trọng.
- Đặt fallback rõ ràng, có UTC offset hoặc hậu tố `UTC`.
- Tránh gửi một chuỗi giờ địa phương không có timezone như `09:00` trong channel có người ở nhiều vùng.

Nếu nghiệp vụ cần biết timezone của người dùng để tính lịch, gửi nhắc riêng hoặc hiển thị ngoài Slack, backend có thể đọc trường timezone trong hồ sơ Slack bằng API phù hợp và scope đọc người dùng tương ứng. Dữ liệu profile có thể thiếu hoặc chưa được cập nhật; cần có timezone mặc định do nghiệp vụ quy định. Không cần truy vấn profile chỉ để hiển thị một Slack date token, vì Slack đã tự render theo người xem.

## 6. Khi tất cả người nhận phải dùng cùng một múi giờ

Một số lịch vận hành phải tuân theo một múi giờ nghiệp vụ thống nhất, ví dụ giờ trực của nhóm tại Việt Nam hoặc thời gian đóng sổ theo múi giờ của trung tâm dữ liệu. Trong trường hợp đó, không chỉ dựa vào Slack date token vì token được hiển thị theo timezone của người xem.

Hãy định dạng `Instant` bằng `ZoneId` đã quy định và ghi rõ tên múi giờ hoặc UTC offset trong nội dung. Dùng IANA zone ID như `Asia/Ho_Chi_Minh` thay vì tự cộng một số giờ cố định; `ZoneId` có thể xử lý quy tắc DST của các vùng có thay đổi giờ mùa hè.

```java
ZoneId operationsZone = ZoneId.of("Asia/Ho_Chi_Minh");
DateTimeFormatter formatter = DateTimeFormatter
    .ofPattern("dd/MM/yyyy HH:mm XXX '['VV']'")
    .withZone(operationsZone);

String fixedZoneTime = formatter.format(maintenanceStart);
String message = "Lịch bảo trì theo giờ vận hành: " + fixedZoneTime;
```

Ví dụ kết quả sẽ có dạng `13/12/2026 09:00 +07:00 [Asia/Ho_Chi_Minh]`. Mọi người nhận cùng một chuỗi giờ nghiệp vụ, dù cài timezone Slack khác nhau. Có thể kết hợp cả hai cách nếu cần: hiển thị Slack date token cho giờ địa phương của người xem, rồi ghi thêm giờ của trung tâm vận hành trong ngoặc.

Không dùng `ZoneOffset.ofHours(7)` làm thay thế cho timezone trong các nghiệp vụ có DST hoặc thay đổi quy tắc pháp lý. `ZoneId` theo vùng là nguồn quy tắc tốt hơn. Nếu hệ thống chạy ở nhiều môi trường, đưa timezone nghiệp vụ vào cấu hình được kiểm soát thay vì lấy timezone mặc định của máy chủ.

## 7. Xử lý lịch hẹn và thời điểm người nhận nhập

Thời điểm do người dùng nhập thường là local date/time, ví dụ “09:00 ngày mai theo giờ của tôi”. Backend phải biết timezone của người dùng trước khi đổi thành `Instant` để gửi Slack. Nếu chỉ parse `09:00` theo timezone máy chủ, kết quả có thể sai khi ứng dụng được triển khai ở vùng khác.

Ví dụ chuyển một thời điểm địa phương thành Instant:

```java
LocalDateTime requestedLocalTime = LocalDateTime.of(
    2026, 12, 14, 9, 0
);
ZoneId recipientZone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime recipientTime = requestedLocalTime.atZone(recipientZone);
Instant scheduledAt = recipientTime.toInstant();
long slackTimestamp = scheduledAt.getEpochSecond();
```

Trong hệ thống có timezone thay đổi theo DST, một local time có thể không tồn tại hoặc xuất hiện hai lần khi đồng hồ chuyển đổi. Với lịch hẹn quan trọng, cần xác định chính sách cho trường hợp này (từ chối, chọn offset sớm/muộn hoặc yêu cầu người dùng xác nhận). Sau khi đã xác định thời điểm tuyệt đối, lưu `Instant` và timezone gốc nếu cần giải thích lịch theo địa phương.

Khi gửi nhắc riêng tới từng người nhận, có thể dùng cùng một `Instant` với Slack date token để Slack render theo timezone từng người. Nếu lịch là lịch chung của nhóm theo giờ trung tâm, định dạng cố định bằng `ZoneId` như phần trước.

## 8. Lỗi thường gặp khi định dạng ngày giờ

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Truyền milliseconds thay cho seconds | Slack diễn giải timestamp sai, có thể ra ngày ở tương lai rất xa | Dùng `Instant.getEpochSecond()` |
| Gửi local time mà không có timezone | Người nhận hiểu sai thời điểm | Chuyển sang `Instant` hoặc ghi rõ timezone |
| Nghĩ fallback đặt timezone hiển thị | Người xem vẫn thấy giờ theo timezone Slack của họ | Xem fallback là văn bản dự phòng, không phải cấu hình timezone |
| Chỉ dùng `{time}` cho deadline | Thiếu ngày, dễ nhầm khi qua nửa đêm hoặc khác ngày địa phương | Kết hợp ngày và giờ |
| Dùng timezone mặc định của JVM | Kết quả thay đổi giữa máy local, container và production | Chỉ định `ZoneId` rõ ràng |
| Dùng abbreviation mơ hồ như `CST` | Có thể chỉ nhiều timezone khác nhau | Ghi IANA zone ID hoặc UTC offset |
| Đặt token vào `plain_text` của Block Kit | Token có thể hiển thị như văn bản thường | Dùng `mrkdwn` text object |
| Tin rằng mọi người đã đọc vì Slack hiển thị đúng giờ | Nhầm việc render với xác nhận tiếp nhận | Theo dõi xác nhận người dùng bằng quy trình riêng nếu cần |

## 9. Kiểm thử định dạng và timezone

Kiểm thử cả giá trị timestamp, nội dung Slack formatting và cách hiển thị ở client. Một bộ kiểm thử cơ bản:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| `Instant` chuẩn UTC | Epoch seconds đúng với thời điểm nguồn |
| Timestamp ở giây cuối ngày | Ngày hiển thị chính xác theo timezone của người xem |
| Cùng timestamp, hai tài khoản Slack có timezone khác nhau | Mỗi người thấy giờ địa phương tương ứng |
| Fallback trên client không render token | Chuỗi fallback có ngày, giờ và timezone rõ ràng |
| `ZoneId.of("Asia/Ho_Chi_Minh")` | Giờ nghiệp vụ có offset `+07:00` |
| Vùng có DST tại thời điểm chuyển đổi | Local time mơ hồ/không tồn tại được xử lý theo chính sách |
| Timestamp milliseconds bị đưa vào hàm | Kiểm thử phát hiện sai đơn vị hoặc giá trị vượt phạm vi hợp lý |
| Block Kit `mrkdwn` | Slack render token ngày giờ |
| Block Kit `plain_text` | Không dựa vào token Slack để render |

Trong kiểm thử đơn vị, dùng `Clock` hoặc `Instant` cố định thay vì `Instant.now()` để kết quả có thể lặp lại. Trong kiểm thử tích hợp, dùng workspace thử nghiệm với tài khoản có timezone khác nhau và kiểm tra cả desktop lẫn mobile nếu thông báo được sử dụng trên nhiều thiết bị.

## 10. Nguyên tắc áp dụng

- Lưu thời điểm nghiệp vụ dưới dạng `Instant`/UTC; không dùng local time thiếu timezone làm nguồn dữ liệu.
- Dùng cú pháp `<!date^timestamp^token_string|fallback_text>` để Slack tự hiển thị giờ địa phương của người xem.
- Truyền Unix timestamp theo giây bằng `Instant.getEpochSecond()`.
- Chọn token ngày giờ phù hợp; dùng cả ngày và giờ cho deadline hoặc lịch quan trọng.
- Ghi fallback dễ đọc và có timezone rõ ràng; fallback không điều khiển timezone của Slack.
- Nếu mọi người phải theo một múi giờ nghiệp vụ, định dạng bằng `ZoneId` IANA và ghi rõ zone/offset.
- Dùng `mrkdwn` khi cần Slack formatting trong Block Kit; không dựa vào token trong `plain_text`.
- Kiểm thử timezone người nhận, DST, ngày qua nửa đêm và đơn vị timestamp.

Khi tách thời điểm tuyệt đối khỏi cách hiển thị địa phương, ứng dụng Java/Spring có thể gửi cùng một sự kiện tới nhiều người nhận mà mỗi người vẫn hiểu đúng giờ của mình. Với lịch vận hành chung, việc ghi rõ múi giờ nghiệp vụ giúp toàn đội phối hợp theo một mốc thời gian thống nhất.
