---
chapters:
  - "Vòng đời nhà cung cấp"
  - "Vốn lưu động và chu kỳ tiền mặt"
lessons:
  - "Phân biệt cam kết mua hàng với chi phí, tồn kho hoặc công nợ đã được ghi nhận"
  - "Đối chiếu hai bên hoặc ba bên giữa đơn mua, nhận hàng và hóa đơn"
  - "Nhận diện hóa đơn trùng bằng đối tác, số hóa đơn, ngày và giá trị"
  - "Khóa hoặc giải phóng hóa đơn theo kết quả đối chiếu và phê duyệt"
  - "Đối chiếu công nợ nhà cung cấp với xác nhận đối tác và sổ cái"
  - "Kiểm tra tín dụng, công nợ quá hạn và điều kiện chấp nhận đơn hàng"
  - "Xác nhận hai kênh cùng đặt lượng hàng cuối và theo dõi đơn phải chờ bổ sung"
  - "Xử lý đơn vượt hạn mức tín dụng và kiểm tra lại dư nợ sau khi người có thẩm quyền giải phóng đơn"
  - "Xử lý hàng bán trả lại, giảm giá và chứng từ điều chỉnh"
  - "Đối chiếu yêu cầu trả hàng gửi lặp với số lượng thực nhập lại và số tiền giảm công nợ"
  - "Thực hành chốt một chuyến giao tách tải có phụ phí tranh chấp và chứng từ điều chỉnh"
  - "Đối chiếu phiếu xuất của kho thuê ngoài đến trễ với hai chuyến đã được nhà vận tải xác nhận"
  - "Tính lại giá trị tồn và giá vốn khi cước nhập khẩu được phân bổ sau khi đã bán một phần hàng"
  - "Phân biệt tạo đề nghị, phát hành lệnh, ngân hàng thực hiện và ERP ghi nhận"
  - "Quản lý thanh toán bị từ chối, trả lại hoặc thực hiện một phần"
  - "Nhập sao kê và đối chiếu giao dịch ngân hàng với sổ tiền gửi"
  - "Đối chiếu lệnh chi bị trả từng dòng với sao kê sau khi gửi bù đúng khoản chưa thanh toán"
  - "Lập bảng đối chiếu hai chiều khi bên bán đã ghi hóa đơn nội bộ còn bên mua chưa nhận hàng"
  - "Phân tích một chu trình mua vật tư từ đề nghị đến nhận hàng, hóa đơn và thanh toán"
  - "Phân tích một đơn bán từ kiểm tra tồn đến giao hàng, ghi nhận và thu tiền"
  - "Phân tích giao dịch nội bộ có hàng đang chuyển và số dư hai bên chưa khớp"
  - "Dự án thương mại từ hai lần nhận hàng đến trả một phần, thu tiền và đối chiếu khóa sổ"
---
# TM-08 · Từ đơn mua đến khóa sổ công ty thương mại

## Phạm vi và quy ước

Công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Chốt sổ lúc 23:59 ngày 30/06/2026. Ca chính dùng VND, giả định tiền thuế, chiết khấu và chênh lệch tỷ giá đều bằng 0. Hàng HH-08 tính theo chiếc. Tồn đầu, phải thu và phải trả của ca chính đều bằng 0. Hàng trả lại đủ điều kiện bán. Giá mua ban đầu 100.000 đồng/chiếc. Phân bổ cước mua theo số lượng cho toàn bộ lô, kể cả hàng đã bán. Không cộng cước giao cho khách vào giá nhập.

**Hồ sơ mua hàng.** NCC-08 có mã đăng ký mẫu DK08, tài khoản thử TK08 và quyền bán HH-08 cho M01 đến 30/06. Hồ sơ mới NCC-88 có cùng DK08 nhưng khai tài khoản khác, phải chuyển xác minh trước khi cấp mã. Tách người yêu cầu, người xác minh và trưởng mua phê duyệt. PR-08 được duyệt ngày 01/06 cho 100 chiếc. Hạn giao lần đầu 04/06 và lần hai 06/06. Hàng đều đạt, tỷ lệ giao đúng hạn theo số chiếc là 60%, đợt hai trễ một ngày.

## Nhật ký thương mại

| Ngày | Mã | Sự kiện |
|---|---|---|
| 02/06 | PO-08 | Đặt 100 chiếc của NCC-08, tổng 10.000.000. |
| 04/06 | GR-81, IV-81 | Nhập 60 chiếc lô L8 vào kiện HU-81, vị trí A01. Chấp nhận hóa đơn 6.000.000, chưa thanh toán. |
| 05/06 | HOLD-08 | Đình chỉ mua mới do đề nghị đổi tài khoản. Đơn cũ còn 40 chiếc. |
| 07/06 | GR-82, IV-82 | Sau phê duyệt tiếp tục đơn cũ, nhập 40 chiếc cùng lô vào HU-82, vị trí A02. Hóa đơn 4.000.000. |
| 09/06 | SO-08 | Bán chịu 75 chiếc cho KH-08, giá 160.000 đồng/chiếc. Hạn mức trước khi bán còn 13.000.000. |
| 10–11/06 | DL-81, DL-82 | Giao 50 từ A01 rồi 25 từ A02. Tổng tiền hàng hai lần giao là 12.000.000. |
| 12/06 | AR-08 | Nhận đủ phiếu xuất và lập một hóa đơn 12.000.000 cho cả hai lần giao. |
| 12/06 | RT-08, CM-08 | Khách trả 5 chiếc lô L8 từ DL-82 vào kiện mới HU-RT08 tại A02. Nhập lại và giảm phải thu 800.000. Yêu cầu RT-08 gửi lại giữ nguyên mã. |
| 15/06 | IN-08 | Nhận hóa đơn cước mua 1.000.000 của VC-01 và phân bổ cho 100 chiếc. |
| 20/06 | RC-08 | Khách trả 8.000.000, tham chiếu AR-08. |

**Đình chỉ và mở lại.** Trước ngày 07/06, người mua thử đặt thêm 10 chiếc của NCC-08 tại tổ chức M01. Theo quy tắc mẫu, chặn đơn mới, giữ nguyên 40 chiếc còn mở và công nợ 6.000.000. Trưởng mua duyệt tiếp nhận nốt PO-08, không mở quyền đặt mới. Kế toán khóa thanh toán độc lập đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký vào 16/06. Hồ sơ đổi ngân hàng bị bác, tiếp tục dùng tài khoản cũ đã xác minh. Không cho người đề nghị tự gỡ khóa. Nhánh thử riêng chỉ chặn IV-81 thì IV-82 vẫn được đề xuất nếu không còn khóa cấp đối tác. Sau khi hoàn tất PO-08, đối chiếu công nợ trước khi ngừng dùng hồ sơ và giữ lịch sử. Trong nhánh riêng, nhu cầu mới 10 chiếc chỉ chuyển sang NCC-09 sau khi xác nhận chưa có đơn mua thay thế. Trong nhánh IV-81, dung sai số lượng bằng 0, đơn giá đúng 100.000 đồng. Giữ bản nháp 61 chiếc vì vượt một chiếc, tương ứng 100.000 đồng. Đây là khóa riêng hóa đơn chờ xử lý sai lệch, độc lập với khóa đối tác. Chỉ ghi bản đúng 60 chiếc, chặn bản trùng cùng nhà cung cấp, số hóa đơn và giá trị.

**Kho và vận tải.** Khi xác nhận DL-82, máy quét gửi lại cùng tác vụ lấy 25 chiếc. Không được trừ thêm lần nữa. Sau RT-08, A01 có 10 chiếc trong HU-81, A02 có 15 chiếc trong HU-82 và 5 chiếc trong HU-RT08. Đối chiếu 30 chiếc lô L8, giữ riêng kiện hàng trả. Gửi lại RT-08 không tạo kiện hoặc phiếu giảm thứ hai. Tách riêng nhánh kiểm kê khi tác vụ vẫn mở, ghi giờ chốt và hoàn tất đối chiếu trước khi duyệt chênh lệch. Mỗi chiếc nặng 1 kg. Xe chở tối đa 50 kg. FO-81 chở DL-81 ngày 10/06, FO-82 chở DL-82 ngày 11/06 do dời lịch nhận một ngày. Biểu cước mỗi chuyến bằng 200.000 cộng 8.000 đồng/kg thực giao và phụ phí 50.000 một lần. Tiền trước phụ phí lần lượt là 600.000 và 400.000. VC-02 đòi 1.150.000 vì lặp một phụ phí. Chỉ chấp nhận 1.100.000 sau điều chỉnh, hạch toán riêng vào chi phí bán hàng, chưa chi. Phiếu xuất DL-82 của kho thuê ngoài tới ERP ngày 12/06, trước RT-08. Dùng ngày xuất thực 11/06 và khóa DL-82 để khớp FO-82, không tạo thêm chuyến.

**Đối chiếu giờ giao nhận.** Lấy giờ nhận thực tế trừ giờ hẹn đã được khách duyệt gần nhất. Số dương là trễ. Mốc ERP nhận phiếu xuất dùng để đo độ trễ ghi nhận của kho, không dùng để tính giờ giao hàng.

| Chuyến | Xuất kho | Hẹn đầu | Hẹn đã duyệt | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Khách duyệt dời lịch FO-82 vào 09:00 ngày 10/06. FO-81 sớm 10 phút, FO-82 trễ 20 phút theo lịch mới và 24 giờ 20 phút theo lịch gốc. Phiếu xuất DL-82 về sau 23 giờ. Ngày 12/06, lập AR-08 lúc 08:00 rồi nhận RT-08 lúc 10:00.

**Thử riêng tại kho và trên tuyến.** Đặt lại dữ liệu sau mỗi phép thử. Tách HU-82 thành 35 chiếc đạt và 5 chờ kiểm, tổng tồn vật lý giữ nguyên 40. Nếu chỉ lấy được 23 trên yêu cầu 25 thì còn 2 mở. Nếu đã lấy 25 nhưng khách giảm xuống 20 trước xuất, trả 5 về A02. Với hai đơn độc lập cùng tuyến có tải 30 và 25 kg, một xe 50 kg không chở đủ. Nếu nhà vận tải từ chối chuyến thứ hai, giữ 25 kg chờ phân công và cập nhật giờ dự kiến.

## Hai tình huống độc lập trước khi giao hàng

Đặt lại dữ liệu sau mỗi lần thử. Hai tình huống không thay đổi doanh thu, tồn và khoản phải thu của SO-08.

- **Chặn tín dụng.** Hạn mức KH-08 là 13.000.000, dư nợ cũ 2.000.000 và chưa có đơn giữ hạn mức. Đơn SO-CR08 trị giá 12.000.000 làm tổng dự kiến lên 14.000.000, vượt 1.000.000. Chặn giao và ghi lý do. Nhân viên bán hàng không được tự gỡ. Sau khi đối chiếu khoản trả nợ cũ 1.500.000, trưởng tín dụng kiểm tra lại và phê duyệt REL-08. Tổng sử dụng sau duyệt là 12.500.000, còn 500.000. Khi lập hóa đơn, thay phần giữ trên đơn bằng công nợ tương ứng, không tính cả hai lần.
- **Bán chiếc cuối.** K01 chỉ còn 1 chiếc HH-08 khả dụng, chưa giữ chỗ, không cho phép tồn âm. POS-08 và WEB-08 cùng yêu cầu 1 chiếc lúc 09:00. Hệ thống thử chốt giữ chỗ POS-08 trước. WEB-08 chờ bổ sung, chưa được giao hay thu tiền. Sau lần giữ đầu tiên, tồn vật lý 1, đã giữ 1, khả dụng 0. Gửi lại POS-08 giữ nguyên trạng thái. Xuất cho POS-08 đúng một lần thì tồn về 0. Thử lại từ đầu với WEB-08 chốt trước, kết quả đổi bên. Nếu đơn thắng bị hủy trước xuất, giải phóng đúng 1 chiếc rồi mới cấp cho đơn chờ.

## Mô phỏng ngân hàng PAY-08

Chỉ dùng tệp giả lập ở môi trường thử. Ngày 18/06, NV-LAP lập lô gồm P1 cho NCC-08 trả IV-81 và IV-82 tổng 10.000.000, P2 cho VC-01 trả IN-08 số tiền 1.000.000. NV-DUYET kiểm tra tổng 11.000.000 và phê duyệt trước khi gửi. Mẫu dòng gồm mã lô, mã lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc. Không đưa thông tin tài khoản thật vào dữ liệu thử.

| Giờ | Sự kiện mô phỏng | Trạng thái cần kiểm tra |
|---|---|---|
| 09:00 | ACK-08 xác nhận đã nhận tệp | Cả hai dòng còn chờ kết quả. |
| 09:03 | Mất phản hồi P1, P2 bị trả vì sai mã thụ hưởng | Tra cứu P1 theo mã gốc, không gửi lại cả lô. IN-08 còn mở. |
| 09:10 | Sao kê BK-81 ghi nợ 10.000.000 cho P1 | Đối chiếu đúng hai hóa đơn NCC-08, chỉ một lần ghi nợ. |
| 10:00 | Sửa mã VC-01, duyệt lô PAY-08R chỉ có P2R tham chiếu P2 | Giữ lịch sử từ chối P2, không lập thêm hóa đơn. |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R, gửi lại cùng thông báo | Hai dòng sao kê duy nhất, tổng chi 11.000.000. |

## Số kiểm soát và bài đối chứng

- Cước mua tăng giá mỗi chiếc thêm 10.000. Cuối kỳ còn 30 chiếc trị giá 3.300.000. Giá vốn thuần 7.700.000, gồm 700.000 cước. Doanh thu thuần 11.200.000, lãi gộp 3.500.000 và phần còn lại sau cước bán là 2.400.000.
- Phải thu KH-08 còn 3.200.000. Phải trả NCC-08 và VC-01 bằng 0, VC-02 còn 1.100.000. Dòng tiền thuần của các giao dịch mẫu là âm 3.000.000. Số dư tiền đầu kỳ 20.000.000, cuối kỳ 17.000.000. Trên sổ cái giản lược sau kết chuyển, tiền 17.000.000 cộng phải thu 3.200.000 và hàng tồn 3.300.000 bằng tổng phải trả 1.100.000, vốn đầu kỳ 20.000.000 và kết quả kỳ này 2.400.000. Hai bên cùng bằng 23.500.000.
- Khi so Odoo với ERPNext, dừng lần đầu tại GR-81. Chọn chính sách lập hóa đơn theo hàng đã nhận. So số nhận 60, số còn mở 40 và giá trị đủ điều kiện 6.000.000. Ghi phiên bản, cấu hình, chứng từ và thời điểm ghi sổ. Dùng lại đúng PO-08, HH-08 và mốc GR-81 khi so với SAP hoặc Dynamics. Tách phần chỉ đọc tài liệu khỏi phần đã chạy thử.

## Đối chứng riêng về thuế và giao dịch nội bộ

- Thử tính riêng thuế giả lập bằng 10% giá chưa thuế trên AR-08 và CM-08, không dùng làm căn cứ thuế thực tế. Thuế đầu ra 1.200.000, giảm 80.000. Tổng phải thu sau trả hàng và trước thu tiền là 12.320.000. Không cộng thuế này vào ca chính.
- IC-08 là giao dịch mua bán giữa hai pháp nhân, dùng riêng mã HH-IC. Theo điều kiện giao của bài thử, quyền kiểm soát chuyển khi bên giao bàn giao cho nhà vận tải ngày 30/06. TM01 giao 10 chiếc giá 200.000 đồng/chiếc cho TM02 và ghi phải thu nội bộ 2.000.000 ngày 30/06. Lịch nguồn của bên mua chỉ ghi nhận hàng và phải trả ngày 01/07. Trước điều chỉnh cuối tháng 6 có 10 chiếc đang chuyển và lệch 2.000.000 giữa hai sổ chi tiết. Trước khi khóa kỳ, kế toán TM02 phê duyệt bút toán bổ sung hàng đang chuyển và phải trả nội bộ cùng 2.000.000. Đối chiếu hai bên về chênh lệch 0. Ngày 01/07 chuyển hàng đang đi đường sang tồn tại kho. Nếu quy trình nhận tự ghi khoản phải trả thì hoàn nhập bút toán tạm trước khi ghi nhận chính thức. Sau nhận chỉ còn một khoản phải trả 2.000.000. Theo dõi IC-08 riêng với KH-08 và mã HH-08.

## Biến thể độc lập về vốn lưu động

Dùng sổ tổng hợp 30 ngày của toàn công ty, đơn vị triệu đồng. Không cộng số của PO-08 vào bảng này. Phải thu đầu và cuối kỳ 80 và 100, tồn kho 100 và 140, phải trả thương mại 50 và 70. Bán chịu thuần 270, giá vốn 180, mua chịu 220. Tất cả cùng kỳ, cùng phạm vi. Thu khách 250, chi nhà cung cấp 200, chi lương 60, không có dòng tiền khác. Tiền đầu kỳ 40, cuối kỳ 30. Mỗi số dư bình quân bằng trung bình đầu và cuối kỳ. Làm tròn ở kết quả cuối.

DSO = 90 × 30 / 270 = 10 ngày. DIO = 120 × 30 / 180 = 20 ngày. DPO = 60 × 30 / 220 = 8,18 ngày. Chu kỳ = DIO + DSO − DPO = 21,82 ngày. Nếu báo cáo khác dùng giá vốn làm mẫu số DPO, kết quả là 10 ngày và chu kỳ còn 20 ngày. Giải thích khác biệt định nghĩa trước khi kết luận sai dữ liệu. Kỳ có mẫu số bằng 0 hiển thị không xác định. Trong số dư cuối kỳ có khoản 15 triệu đến hạn ngày 28 nhưng dự kiến thu ngày 02 tháng sau và 20 triệu hàng chưa luân chuyển trong kỳ. Nếu thu khoản 15 triệu ngay ngày 28, phải thu cuối kỳ giảm còn 85, DSO còn 9,17 ngày và tiền cuối kỳ tăng lên 45. Thử riêng việc dời 10 triệu tiền chi nhà cung cấp sang tháng sau theo thỏa thuận, phải trả cuối kỳ thành 80, DPO thành 8,86 ngày và tiền cuối kỳ thành 40.
