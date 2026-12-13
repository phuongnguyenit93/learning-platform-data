# Slack Connect và phạm vi người có thể nhìn thấy thông báo

## 1. Slack Connect là gì?

**Slack Connect** cho phép các tổ chức trao đổi với nhau trong một channel được chia sẻ hoặc trong cuộc trò chuyện trực tiếp với người bên ngoài. Người tham gia vẫn sử dụng workspace của tổ chức mình; họ không vì tham gia Slack Connect mà trở thành thành viên có quyền truy cập toàn bộ workspace của đối tác.

Trong một channel Slack Connect, thành viên thuộc các tổ chức tham gia có thể cùng trao đổi trong một không gian chung. Ví dụ, đội hỗ trợ của công ty cung cấp dịch vụ và đội kỹ thuật của khách hàng có thể phối hợp xử lý một sự cố trong channel được chia sẻ. Mỗi tổ chức vẫn quản lý người dùng, chính sách và cấu hình workspace của mình.

Với hệ thống Java/Spring gửi thông báo, điểm quan trọng là **channel đích quyết định nhóm người có khả năng xem nội dung**. Nếu ứng dụng gửi cảnh báo nội bộ vào channel Slack Connect, những thành viên bên ngoài có quyền tham gia channel cũng có thể đọc cảnh báo đó. Vì vậy, Slack Connect phải được xem là một ranh giới chia sẻ dữ liệu với tổ chức khác, không đơn thuần là một channel nội bộ có thêm vài thành viên.

Slack Connect không tự động mở quyền cho toàn bộ tổ chức đối tác. Người dùng bên ngoài phải tham gia cuộc trò chuyện hoặc channel được chia sẻ theo quy trình mời và chấp thuận áp dụng cho workspace. Quyền truy cập của họ bị giới hạn theo những cuộc trò chuyện họ được tham gia và chính sách của các tổ chức liên quan.

## 2. Phân biệt các loại cuộc trò chuyện và người tham gia

Các loại channel và cuộc trò chuyện có phạm vi hiển thị khác nhau. Không nên suy ra đối tượng nhận chỉ từ tên channel hoặc việc channel có thể tìm kiếm được.

| Loại | Ai có thể xem nội dung? | Ý nghĩa khi gửi thông báo |
|---|---|---|
| Public channel nội bộ | Thành viên trong workspace có quyền truy cập và tìm thấy channel theo chính sách của workspace | Phù hợp với thông tin nội bộ cần nhiều nhóm cùng theo dõi; public không có nghĩa là công khai trên Internet |
| Private channel nội bộ | Thành viên được mời vào channel | Dùng cho nhóm có phạm vi hẹp; không phải mọi thành viên workspace đều đọc được |
| Slack Connect shared channel | Thành viên của các workspace tham gia đã được cấp quyền vào channel | Nội dung có thể được xem bởi cả người nội bộ lẫn người thuộc tổ chức đối tác |
| DM nội bộ | Những người tham gia cuộc trò chuyện | Phù hợp với trao đổi trực tiếp có phạm vi người nhận cụ thể |
| DM với người bên ngoài qua Slack Connect | Những người tham gia từ các tổ chức liên quan | Nội dung được chia sẻ trực tiếp với đối tác; không nên dùng để gửi thông tin chỉ dành cho nội bộ |

**Slack Connect và guest account là hai mô hình khác nhau.** Với guest, một tài khoản bên ngoài được cấp quyền trong workspace của tổ chức chủ trì và chỉ được truy cập những channel được cho phép. Với Slack Connect, người bên ngoài vẫn ở workspace của tổ chức họ và cùng tham gia channel được chia sẻ. Khi kiểm tra quyền truy cập, cần xác định đúng mô hình đang sử dụng.

Một channel có thể thay đổi phạm vi theo thời gian, chẳng hạn được chia sẻ thêm với một tổ chức hoặc có thêm thành viên được mời. Do đó, danh sách người nhận thực tế cần được quản lý và rà soát định kỳ; không nên coi cấu hình channel tại thời điểm triển khai ứng dụng là bất biến.

## 3. Ai có thể nhìn thấy một thông báo?

Khi một ứng dụng đăng message vào Slack, phạm vi người có thể xem nội dung trước hết phụ thuộc vào conversation đích và tư cách thành viên của người dùng trong conversation đó.

### 3.1 Message trong channel

Một message được đăng vào channel sẽ xuất hiện trong luồng trao đổi của channel. Thành viên có quyền truy cập có thể đọc message theo quyền và chính sách của workspace. Nếu đó là channel Slack Connect, người tham gia từ các tổ chức được kết nối cũng có thể nhìn thấy message.

Điều này áp dụng cho nội dung do ứng dụng gửi, bao gồm:

- Văn bản trong trường `text`.
- Các khối Block Kit như section, context, fields và button.
- Tệp hoặc hình ảnh được chia sẻ trực tiếp vào channel.
- Nội dung reply trong thread và các cập nhật được broadcast ra luồng chính.
- Liên kết, tiêu đề, đoạn xem trước hoặc dữ liệu ngữ cảnh được hiển thị kèm message.

Không nên nghĩ rằng chỉ phần văn bản chính mới có rủi ro chia sẻ. Một button có thể chứa URL nội bộ; một block context có thể để lộ tên khách hàng; một tệp đính kèm có thể chứa log hoặc dữ liệu giao dịch. Tất cả thành phần được gửi vào channel đều cần được xem xét theo cùng phạm vi người nhận.

### 3.2 Message trong thread

Thread giữ các reply gắn với message gốc. Reply trong thread có cùng phạm vi người xem của channel chứa thread. Đưa nội dung vào thread không biến nó thành cuộc trao đổi riêng giữa người gửi reply và người tạo message gốc.

Tham số `reply_broadcast` trong `chat.postMessage` có thể làm reply xuất hiện thêm ở luồng chính của channel. Việc broadcast thay đổi cách message được hiển thị và thu hút chú ý; nó không thu hẹp hoặc mở rộng danh sách thành viên có quyền truy cập channel. Nếu channel được chia sẻ qua Slack Connect, reply được broadcast vẫn có thể được người tham gia bên ngoài nhìn thấy.

### 3.3 Mention và thông báo đẩy

Mention một người hoặc nhóm giúp thu hút sự chú ý của người nhận, nhưng mention không cấp quyền truy cập cho người chưa tham gia conversation. Ngược lại, người có quyền xem channel có thể đọc message ngay cả khi họ không được mention.

Khả năng một thành viên nhận push notification còn phụ thuộc vào trạng thái hoạt động, cài đặt thông báo, chế độ không làm phiền, mute channel và quy tắc mention của Slack. Vì thế:

- **Có quyền xem** không đồng nghĩa chắc chắn nhận thông báo đẩy.
- **Được mention** không đồng nghĩa người đó đã đọc hoặc xử lý sự kiện.
- **Không được mention** không có nghĩa nội dung được giữ riêng tư với người đó nếu họ vẫn là thành viên channel.

Không dùng mention như một cơ chế phân quyền hoặc bảo mật. Quyền truy cập phải được kiểm soát ở cấp conversation và chính sách dữ liệu.

## 4. Những dữ liệu có thể bị chia sẻ qua Slack Connect

Khi gửi message vào channel được chia sẻ, ứng dụng cần giả định rằng người tham gia bên ngoài có thể xem nội dung message và các thành phần liên quan trong channel theo quyền truy cập của họ. Các loại dữ liệu thường dễ bị bỏ sót gồm:

| Thành phần | Rủi ro chia sẻ | Cách xử lý |
|---|---|---|
| Tên dịch vụ, môi trường, phiên bản | Có thể tiết lộ cấu trúc hệ thống hoặc thông tin triển khai nội bộ | Chỉ gửi thông tin đối tác cần biết; dùng tên hoặc mã định danh phù hợp |
| Nội dung lỗi và stack trace | Có thể chứa đường dẫn, tên lớp, truy vấn, hostname hoặc dữ liệu đầu vào | Làm sạch và rút gọn; không gửi stack trace thô vào channel đối tác |
| Request/response payload | Có thể chứa thông tin cá nhân, token hoặc dữ liệu nghiệp vụ | Không gửi payload thô; chỉ trích xuất trường đã được phê duyệt |
| Correlation ID, trace ID, incident ID | Có thể cho phép tra cứu hệ thống nội bộ nếu liên kết không được bảo vệ | Dùng mã không mang bí mật; bảo vệ dashboard và log đích bằng xác thực riêng |
| URL trong message hoặc button | Có thể dẫn đến hệ thống nội bộ hoặc tài nguyên chia sẻ rộng | Kiểm tra quyền truy cập của URL; tránh link có token trong query string |
| File, ảnh chụp màn hình và log đính kèm | Có thể chứa nhiều dữ liệu hơn phần message hiển thị | Kiểm tra nội dung, metadata và quyền truy cập trước khi tải lên |

Slack Connect không đồng nghĩa người ngoài được quyền truy cập các hệ thống nội bộ được nhắc đến trong message. Tuy nhiên, tên tài nguyên, đường dẫn, nội dung xem trước và thông tin trong file vẫn có thể bị lộ ngay cả khi họ không mở được hệ thống đích. Không dựa vào việc một URL sẽ trả về lỗi truy cập để coi nội dung URL là an toàn.

Chính sách lưu giữ, xuất dữ liệu, tuân thủ và xóa message có thể phụ thuộc cấu hình cũng như chính sách của từng tổ chức tham gia. Không giả định rằng xóa message trong giao diện sẽ xóa mọi bản sao, bản xuất hoặc dữ liệu đã được lưu theo chính sách riêng của tổ chức khác. Với nội dung nhạy cảm, cần tuân thủ quy định chia sẻ và lưu trữ dữ liệu của tổ chức trước khi gửi.

## 5. Thiết kế chính sách định tuyến theo phạm vi người nhận

Ứng dụng nên phân loại nội dung trước khi chọn channel. Việc chọn đích chỉ dựa trên loại sự kiện, chẳng hạn mọi cảnh báo đều gửi vào `#alerts`, có thể làm thông tin nội bộ lọt vào channel được chia sẻ.

Một cách thiết kế là gắn nhãn phân loại cho sự kiện và khai báo phạm vi dữ liệu mà mỗi đích nhận được phép tiếp nhận. Ví dụ:

| Loại thông tin | Đích phù hợp | Ghi chú |
|---|---|---|
| Cảnh báo hạ tầng nội bộ, thông tin bảo mật, stack trace | Channel nội bộ có thành viên được kiểm soát | Không định tuyến sang Slack Connect |
| Trạng thái dịch vụ mà khách hàng cần biết | Channel Slack Connect đã được phê duyệt | Chỉ gửi trạng thái và tác động đã được duyệt |
| Tiến độ xử lý sự cố chung giữa hai tổ chức | Thread của incident trong channel Slack Connect | Không đưa ghi chú điều tra nội bộ vào reply |
| Báo cáo triển khai nội bộ | Channel triển khai nội bộ | Chỉ chia sẻ bản tóm tắt bên ngoài nếu có nhu cầu rõ ràng |

Ví dụ, khi `billing-api` phát hiện lỗi thanh toán, hệ thống có thể tạo hai thông điệp có mục đích khác nhau:

1. Cảnh báo kỹ thuật đầy đủ được gửi đến channel nội bộ của đội trực, kèm trace ID và liên kết log có kiểm soát.
2. Một bản cập nhật đã làm sạch được gửi đến channel Slack Connect của khách hàng, chỉ nêu dịch vụ bị ảnh hưởng, thời điểm, tác động đã xác nhận và mốc cập nhật tiếp theo.

Hai thông điệp có thể cùng tham chiếu một `incident_id` nội bộ, nhưng không nên tái sử dụng nguyên văn nội dung. Bản dành cho đối tác cần được tạo từ một mô hình dữ liệu đã chọn lọc, không phải chỉ xóa một vài dòng nhạy cảm khỏi stack trace.

### Ví dụ cấu hình đích và phân loại dữ liệu

Một cấu hình minh họa có thể khai báo rõ đích nhận và mức dữ liệu được phép gửi:

```yaml
slack:
  destinations:
    internal-alerts:
      channel-id: ${SLACK_INTERNAL_ALERTS_CHANNEL}
      audience: INTERNAL
      allowed-data-classes:
        - OPERATIONAL
        - CONFIDENTIAL

    customer-shared:
      channel-id: ${SLACK_CUSTOMER_SHARED_CHANNEL}
      audience: EXTERNAL_SHARED
      allowed-data-classes:
        - APPROVED_EXTERNAL
```

Đây là cấu trúc cấu hình do ứng dụng tự định nghĩa, không phải schema cấu hình Slack. Các biến môi trường chỉ minh họa cách đưa channel ID vào cấu hình; giá trị thực tế cần được quản lý theo từng môi trường và quyền truy cập. Không lưu webhook URL hoặc token trực tiếp trong file cấu hình được commit vào Git.

Trước khi gửi, notification service có thể kiểm tra chính sách ở mức khái niệm:

```java
public void notify(SlackEvent event, SlackDestination destination) {
    if (!destination.allowedDataClasses().contains(event.dataClass())) {
        throw new IllegalArgumentException(
            "Event data class is not allowed for this Slack destination"
        );
    }

    String safeMessage = messageSanitizer.renderFor(
        event,
        destination.audience()
    );

    slackSender.send(destination.channelId(), safeMessage);
}
```

Đoạn mã chỉ minh họa điểm kiểm tra chính sách; các kiểu `SlackEvent`, `SlackDestination`, `messageSanitizer` và `slackSender` là thành phần do ứng dụng định nghĩa. Trong triển khai thực tế, cần kiểm tra cả phân loại dữ liệu, danh tính tổ chức nhận, trạng thái phê duyệt channel, nội dung block, URL và file đính kèm trước khi gọi Slack API.

## 6. Kiểm soát quyền và cấu hình Slack Connect

Slack Connect có thể chịu sự kiểm soát của nhiều tổ chức. Việc một ứng dụng có token hợp lệ và gọi API thành công không chứng minh rằng nội dung phù hợp để chia sẻ với đối tác. Quy trình quản trị cần làm rõ:

- **Ai được mời:** xác định chủ sở hữu channel, tổ chức đối tác và người phê duyệt việc chia sẻ.
- **Mục đích chia sẻ:** channel phục vụ hỗ trợ, dự án hay trao đổi nghiệp vụ nào; tránh dùng một channel chung cho nhiều quan hệ không liên quan.
- **Thành viên hiện tại:** rà soát người tham gia từ cả hai phía và thu hồi quyền khi họ không còn cần truy cập.
- **Ứng dụng được phép:** xác nhận Slack app hoặc bot có được cài đặt, tham gia channel và gửi nội dung trong channel được chia sẻ theo chính sách của các tổ chức hay không.
- **Dữ liệu được phép:** thống nhất loại thông tin, file và liên kết có thể chia sẻ; áp dụng quy trình phê duyệt cho dữ liệu nhạy cảm.
- **Lưu giữ và tuân thủ:** hiểu chính sách lưu trữ, xuất dữ liệu, kiểm toán và xử lý yêu cầu xóa của các bên liên quan.

Quyền cài đặt ứng dụng và quyền gửi message là hai lớp cần xem xét riêng. Bot token phải có scope phù hợp, bot phải được cấp quyền truy cập conversation theo yêu cầu của Slack và ứng dụng phải tuân thủ chính sách workspace. Một bot có thể gửi được vào channel nội bộ nhưng không nhất thiết được phép gửi vào mọi channel Slack Connect.

Không nên dùng việc kiểm tra tên channel như một biện pháp xác định audience. Tên như `#customer-support` hoặc `#partner-alerts` có thể thay đổi hoặc trùng quy ước. Hãy quản lý channel ID cùng metadata về chủ sở hữu, tổ chức đối tác, audience và phân loại dữ liệu được phép. Khi channel bị thay đổi trạng thái chia sẻ hoặc thành viên, quy trình quản trị cần cập nhật metadata tương ứng.

## 7. Incoming Webhooks, Web API và Slack Connect

Phương thức gửi không làm thay đổi nguyên tắc về audience. Một message được gửi bằng Incoming Webhooks hay `chat.postMessage` vẫn có thể được người ngoài nhìn thấy nếu đích là channel Slack Connect mà họ tham gia.

### Incoming Webhooks

Incoming Webhook thường gắn với một channel được cấu hình khi cài đặt. Nếu webhook được cấu hình cho channel Slack Connect, nội dung gửi qua webhook có thể hiển thị cho những thành viên có quyền xem channel đó, bao gồm người tham gia từ tổ chức đối tác. Vì vậy, cần gắn webhook với đúng môi trường và đúng audience; không dùng chung một webhook cho cả cảnh báo nội bộ lẫn thông báo đối tác.

Webhook URL là thông tin bí mật. Người có URL có thể sử dụng nó để gửi message đến đích đã cấu hình. Bảo vệ URL trong secret manager, không ghi vào log và thu hồi hoặc xoay vòng nếu bị lộ.

### Slack Web API và Slack SDK

Với Web API, ứng dụng thường chỉ rõ channel khi gọi `chat.postMessage`. Slack SDK cung cấp client Java để gọi API thuận tiện hơn. Dù dùng cách nào, lớp định tuyến cần xác thực đích trước khi gửi:

1. Tìm channel từ cấu hình đã được phê duyệt.
2. Kiểm tra audience của channel và phân loại dữ liệu của sự kiện.
3. Tạo nội dung dành riêng cho audience đó, bao gồm text, blocks, link và attachment.
4. Gửi message sau khi các kiểm tra chính sách thành công.
5. Ghi nhận channel ID, kết quả gửi và mã sự kiện; không ghi token, webhook URL hoặc nội dung nhạy cảm vào log.

Không nhận trực tiếp `channel_id` từ request bên ngoài rồi gửi message mà không kiểm tra allowlist. Nếu người dùng có thể tự chọn một channel Slack Connect, họ có thể vô tình hoặc cố ý đưa dữ liệu nội bộ ra ngoài phạm vi đã duyệt.

## 8. Kiểm tra trước khi gửi thông báo ra channel được chia sẻ

Trước mỗi lần gửi đến Slack Connect, hãy xem xét các câu hỏi sau:

1. Channel có thực sự được phê duyệt để trao đổi với đúng tổ chức đối tác không?
2. Thành viên bên ngoài hiện có trong channel có đúng là những người cần nhận thông tin không?
3. Sự kiện có phân loại dữ liệu phù hợp với audience `EXTERNAL_SHARED` không?
4. Nội dung text, Block Kit, button, URL, tệp và metadata có chứa bí mật, dữ liệu cá nhân hoặc thông tin nội bộ không?
5. Liên kết đích có yêu cầu xác thực và giới hạn quyền đúng không? Nội dung xem trước có để lộ dữ liệu không?
6. Message có cần mention hoặc broadcast không, hay chỉ cần reply trong thread?
7. Có cần lưu audit record về sự kiện, đích nhận, phiên bản mẫu và kết quả gửi không?

Đối với dữ liệu nhạy cảm hoặc thông báo có tác động lớn, nên có bước phê duyệt của chủ sở hữu nghiệp vụ hoặc người phụ trách quan hệ đối tác trước khi gửi. Việc phê duyệt cần gắn với loại nội dung và channel cụ thể, không phải một sự cho phép chung cho mọi thông báo trong tương lai.

## 9. Ví dụ xuyên suốt: cập nhật sự cố cho khách hàng

Giả sử một khách hàng và nhà cung cấp dịch vụ có channel Slack Connect để phối hợp hỗ trợ. `billing-api` phát hiện lỗi thanh toán trên production.

**Phía nội bộ:** notification service gửi cảnh báo đầy đủ vào channel nội bộ của đội vận hành. Nội dung có mức độ nghiêm trọng, trace ID, thông tin kỹ thuật đã được phân loại và liên kết đến dashboard nội bộ. Channel này không được chia sẻ với khách hàng.

**Phía đối tác:** hệ thống tạo một bản cập nhật riêng, chẳng hạn: “Một số giao dịch thanh toán đang bị chậm xử lý. Đội kỹ thuật đang điều tra. Bản cập nhật tiếp theo dự kiến sau 15 phút.” Message được gửi vào channel Slack Connect đã được phê duyệt và gắn với thread của incident dành cho khách hàng. Bản cập nhật không chứa stack trace, tên host nội bộ, dữ liệu người thanh toán hoặc URL truy cập dashboard nội bộ.

Khi dịch vụ phục hồi, hệ thống gửi reply cuối cùng vào cùng thread đối tác, nêu thời điểm phục hồi và trạng thái xử lý đã xác nhận. Đội vận hành vẫn lưu chi tiết kỹ thuật trong hệ thống nội bộ. Hai phía cùng theo dõi một sự cố nhưng chỉ nhận lượng thông tin phù hợp với quyền và nhu cầu của mình.

```mermaid
flowchart TD
    A[Su kien loi thanh toan] --> B[Notification service]
    B --> C[Phan loai du lieu va audience]
    C --> D[Canh bao day du cho channel noi bo]
    C --> E[Lam sach noi dung cho doi tac]
    D --> F[Slack channel noi bo]
    E --> G[Kiem tra channel Slack Connect da duyet]
    G --> H[Slack Connect channel va thread]
```

## 10. Những lỗi thiết kế thường gặp

- **Coi public channel là công khai trên Internet:** public chỉ nói về khả năng truy cập trong workspace theo chính sách, không có nghĩa ai trên Internet cũng xem được.
- **Coi Slack Connect là channel nội bộ:** người thuộc tổ chức đối tác tham gia channel có thể xem message, reply và nội dung được chia sẻ ở đó.
- **Cho rằng thread là riêng tư:** reply vẫn có phạm vi người xem của channel; `reply_broadcast` chỉ thay đổi cách hiển thị, không phải quyền truy cập.
- **Dùng mention để kiểm soát người xem:** mention thu hút chú ý, không phải cơ chế phân quyền.
- **Gửi cùng một payload cho nội bộ và đối tác:** stack trace, link dashboard, ID nhạy cảm và file có thể không phù hợp với audience bên ngoài.
- **Chỉ kiểm tra trường `text`:** dữ liệu nhạy cảm có thể nằm trong blocks, button URL, file, link preview hoặc metadata.
- **Tin rằng token hợp lệ nghĩa là channel an toàn:** xác thực thành công không chứng minh audience của channel phù hợp với dữ liệu.
- **Dùng tên channel làm khóa chính sách:** tên có thể thay đổi; cần quản lý channel ID và metadata audience đã được phê duyệt.
- **Bỏ qua thay đổi thành viên và chính sách của đối tác:** phạm vi người xem có thể thay đổi trong vòng đời tích hợp.

Khi xây dựng hệ thống thông báo Slack cho Java/Spring, hãy xem audience là một phần của chính sách định tuyến. Chọn channel theo người cần nhận, phân loại dữ liệu trước khi tạo message, tạo nội dung riêng cho Slack Connect và ghi nhận kết quả gửi. Cách tiếp cận này giúp nhóm phối hợp với đối tác mà vẫn giữ được ranh giới thông tin nội bộ.
