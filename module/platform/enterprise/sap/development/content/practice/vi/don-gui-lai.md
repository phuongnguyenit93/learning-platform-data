---
lessons:
  - "Đối chiếu mã yêu cầu của ứng dụng với định danh chứng từ khi phản hồi tạo đơn bị mất"
  - "Delivery guarantee, xử lý trùng và thứ tự sự kiện"
  - "Consumer idempotent và trạng thái đã xử lý"
  - "Replay, đối soát và theo dõi luồng sự kiện xuyên hệ thống"
  - "Thiết kế ca kiểm thử có sự kiện sửa đơn đến trước sự kiện tạo đơn và một bản gửi lặp"
  - "Tách dịch vụ từ xa khỏi dữ liệu lưu cục bộ và xử lý quá thời gian chờ hoặc lỗi quyền tại hệ thống nguồn"
  - "Thực hành mở rộng CAP với dữ liệu cha con, xử lý lỗi khi gọi S/4HANA và thử gửi lại mà không tạo giao dịch trùng"
  - "Xây iFlow mẫu trên SAP Integration Suite để nối CAP với API S/4HANA và một hệ thống ngoài theo hợp đồng"
  - "Triển khai ánh xạ dữ liệu, mã tương quan và tuyến xử lý lỗi cho iFlow khi quá thời gian chờ, thông điệp trùng hoặc dữ liệu không hợp lệ"
  - "Thực hành kiểm thử luồng xuyên hệ thống bằng gửi lại có kiểm soát và đối chiếu định danh cùng trạng thái ở các đầu nhận"
  - "Kiểm thử quyền thao tác và xung đột phiên bản trên đối tượng RAP bằng hai phiên sửa độc lập"
  - "Xử lý sự kiện có idempotency và cơ chế đối soát"
  - "Kiểm thử hai người cùng sửa đơn qua API, mất phản hồi sau khi lưu và từ chối ghi đè bằng phiên bản cũ"
  - "Bàn giao ứng dụng xử lý đơn hàng kèm hợp đồng API, lịch sử thay đổi và bằng chứng thử lại sau lỗi"
  - "Mô phỏng ứng dụng mất phản hồi sau khi SAP đã lưu đơn và kiểm thử tra cứu lại bằng khóa của đối tác"
---
# PO-4711 · Đối tác gửi lại đơn sau khi mất phản hồi

## Hợp đồng giả lập

Môi trường mô phỏng, giờ Việt Nam ngày 18/06/2026. Đối tác A gửi đơn mua tới công ty bán VN01. Ở phía SAP, kết quả là đơn bán. Khóa yêu cầu gồm hệ thống nguồn EXT, đối tác, tổ chức bán VN01, loại thao tác tạo và số PO. Mã thông điệp phân biệt từng lượt truyền. Dòng 10 là M1, 3 chiếc × 100.000 đồng. Dòng 20 là M2, 5 chiếc × 80.000 đồng. Tổng 700.000 đồng, không thuế. So nội dung sau khi chuẩn hóa số lượng, đơn vị và thứ tự dòng. Không dùng một mình số PO, mã thông điệp hay tổng tiền làm khóa. A mua cho A-01 và B mua cho B-01. Chấp nhận nguyên đơn trong ca chính. Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh.

## Diễn biến và kết quả mong đợi

| Giờ | Lần gửi hoặc sự kiện | Bằng chứng cần có |
|---|---|---|
| 09:00:00 | A gửi MSG-A1 cho PO-4711 | Ghi nhận yêu cầu và khóa nghiệp vụ. Dùng mã theo dõi COR-A. |
| 09:00:02 | SAP lưu SO-8101 rồi mất phản hồi | Đích có một đơn. Bên gửi hết thời gian chờ, trung gian chưa xác định kết quả. |
| 09:00:10 | A gửi MSG-A2 cùng nội dung | Tra cứu khóa tại đích, liên kết lại SO-8101 và trả đúng số đơn cho A. |
| 09:00:12 | Thông báo kết quả của A1 về muộn | Giữ một kết quả cuối và lịch sử hai lần truyền, không tạo thêm đơn. |
| 09:01:00 | B gửi MSG-B1 cũng dùng PO-4711 với cùng hai dòng | Tạo SO-8102 cho B, theo dõi bằng COR-B. B không được nhận số đơn của A. |
| 09:02:00 | A gửi MSG-A3 cùng khóa tạo, đổi M2 thành 6 chiếc | Trả xung đột theo hợp đồng mẫu. Muốn sửa đơn phải dùng quy trình thay đổi có thẩm quyền. |

Sau A2 có đúng một đơn của A, đủ hai dòng, 8 chiếc và 700.000 đồng. Sau B1 có hai đơn độc lập, tổng 16 chiếc và 1.400.000 đồng. A3 không làm tăng số đơn hay thay đổi số lượng. Nếu không kiểm chứng được trạng thái tại đích, giữ yêu cầu chờ đối chiếu, không mặc định đã thất bại. Tách biên nhận kỹ thuật khỏi kết quả nghiệp vụ. Lưu bằng chứng theo khóa, lần gửi, thời điểm ghi nhận, đối tác và số đơn, không chép dữ liệu nhạy cảm vào nhật ký.

## Các nhánh thử độc lập

Đặt lại trạng thái trước mỗi nhánh. Không cộng kết quả các nhánh vào ca chính.

- **Gửi đồng thời.** Hai lần gửi của A tới khi chưa có đơn. Tạo tranh chấp có kiểm soát. Chỉ một lượt được tạo đơn, lượt kia chờ hoặc truy vấn lại. Thử dừng sau khi SAP ghi thành công nhưng trước khi trung gian lưu kết quả. Kết luận dựa trên chứng từ đích. Bộ nhớ khóa của riêng iFlow không chứng minh được SAP chưa ghi đơn.
- **Chấp nhận một phần.** Chỉ dùng khi giao diện thử hỗ trợ bổ sung dòng vào đơn đã có. Tệp EDI-12 chứa PO-4712 với hai dòng như PO-4711. Biên nhận ACK-12 lúc 10:00 chỉ cho biết tệp đã tới. Phản hồi ORD-12 lúc 10:02 gắn đơn SO-8201 với dòng 10 được chấp nhận và từ chối dòng 20 do thiếu ánh xạ M2. Phản hồi phải có số đơn, dòng 10 đã nhận trị giá 300.000 và lỗi dòng 20. Lúc 10:10, sửa ánh xạ và gửi bù riêng dòng 20 trị giá 400.000 cho SO-8201 bằng thao tác bổ sung. Phát lại cùng mã bổ sung không tạo dòng thứ ba. Cuối cùng có một đơn đủ hai dòng, tổng 700.000. Nếu hợp đồng yêu cầu nguyên đơn thì lần đầu không tạo chứng từ.
- **Tạm ngừng.** Thử truy vấn kết quả sau 5, 15 và 30 giây tính từ lúc mất phản hồi. Sau lần thứ ba vẫn chưa xác định thì đưa vào danh sách cần xác minh, giao ca kèm khóa và người phụ trách. Không để tác vụ nền và nhân viên cùng xử lý. Thử xóa trạng thái tạm trong bộ mô phỏng để kiểm tra việc tra cứu chứng từ đích khi hết hạn lưu khóa.
- **Sự kiện.** Bản sửa hợp lệ phiên bản 2 với 6 chiếc M2 đến trước bản tạo phiên bản 1 với 5 chiếc M2. Phiên bản 2 phải được duyệt theo quy trình sửa đơn, độc lập với MSG-A3. Đọc trạng thái gốc hoặc giữ chờ theo hợp đồng. Thử dừng sau khi API mô phỏng đã cập nhật nhưng trước khi xác nhận thông điệp. Phát lại phiên bản 2 và gửi phiên bản 1 muộn không được làm lùi trạng thái hoặc lặp tác động.
- **Tải.** Phát 1.000 yêu cầu tạo có khóa khác nhau, sau đó gửi lặp 100 yêu cầu trong số đó bằng mã mới. Mỗi đơn dùng cùng hai dòng mẫu. Hoàn tất phải có 1.100 lượt gửi, 1.000 đơn, 2.000 dòng, tổng 700 triệu đồng. Đo từ lúc nhận đến kết quả nghiệp vụ. Mục tiêu mô phỏng là phân vị 95 không quá 3 giây ở 20 lượt/giây và hết tồn trong 120 giây sau khi dừng gửi. Báo riêng lỗi và yêu cầu chưa rõ kết quả. Không ghi là đã đạt nếu chưa có số đo.
- **Hóa đơn mua vào.** Trong luồng độc lập, nhà cung cấp C gửi INV-C trước phiếu nhận GR-C của đơn mua PO-C. Theo quy tắc bài tập, chờ nhận đủ 4 chiếc giá 50.000 đồng/chiếc rồi mới xét ghi nhận. Khi GR-C đến, kiểm tra lại đơn, số lượng, giá và tham chiếu. Gửi lặp INV-C chỉ tạo một khoản phải trả 200.000 đồng. Không liên kết hóa đơn này với SO-8101.

## Hai người sửa cùng một đơn

Dùng bản sao SO-8101 của A sau MSG-A2, tách khỏi yêu cầu tạo MSG-A3. Theo hợp đồng thử, hai người SUA-1 và SUA-2 được phép sửa đơn của A. Tài khoản XEM chỉ được đọc. Mỗi lần sửa phải kèm phiên bản đã đọc, chẳng hạn ETag qua If-Match khi giao diện hỗ trợ. V1 và V2 là ký hiệu cho hai giá trị trả về trong bài thử.

| Lúc | Thao tác | Trạng thái tại đích |
|---|---|---|
| 11:00 | Hai người cùng đọc V1 | 3 M1, 5 M2, tổng 700.000 |
| 11:01 | SUA-1 ghi 6 M2 với V1, mạng mất phản hồi sau khi lưu | V2, 3 M1, 6 M2, tổng 780.000 |
| 11:02 | SUA-2 gửi 4 M2 với V1 | Từ chối phiên bản cũ, giữ V2 và 780.000 |
| 11:03 | SUA-1 tra cứu lại, SUA-2 tải bản mới và bỏ thay đổi cũ | Một đơn, một lần sửa thành công |
| 11:04 | XEM thử sửa bằng V2 hợp lệ | Từ chối vì thiếu quyền, dữ liệu giữ nguyên |

Đối chiếu lịch sử theo người sửa, khóa đơn và phiên bản trước sau. Không tự gửi lại thay đổi của SUA-2 bằng phiên bản mới. Phân biệt lỗi quyền, xung đột phiên bản và phản hồi bị mất. Ở bài kiểm thử RAP, kiểm tra trạng thái đối tượng trước và sau mỗi yêu cầu. Ở dự án ứng dụng, nộp thêm phản hồi API, bằng chứng đọc lại và cách giao diện xử lý thông báo.

Nhóm phát triển nộp hợp đồng API và kiểm thử trạng thái ứng dụng. Nhóm tích hợp nộp ánh xạ, lịch sử gửi lại và bảng khóa tới chứng từ. Nhóm vận hành nộp cảnh báo, quyết định xử lý lại, người phê duyệt và xác nhận sau khôi phục.
