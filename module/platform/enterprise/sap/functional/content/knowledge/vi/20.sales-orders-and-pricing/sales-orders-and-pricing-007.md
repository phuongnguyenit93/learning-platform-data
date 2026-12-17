# Kiểm tra khả dụng, xác nhận số lượng và ngày đáp ứng theo giải pháp sử dụng

Kho hiện có 70 EA không đồng nghĩa một order mới được xác nhận 70 EA ngay. Một phần có thể đã phục vụ nhu cầu khác, bị loại khỏi scope hoặc cần bảo vệ. Ngược lại, order có thể được xác nhận cho một ngày tương lai dựa trên receipt được tính trong phạm vi kiểm, dù lượng đó chưa trở thành tồn vật lý.

Bài hướng dẫn kiểm **quantity và date confirmations của sales order** theo giải pháp thực sự đang dùng. Nội dung SAP Functional nối dữ liệu bán hàng, tồn kho, mua hàng/sản xuất, lịch logistics và các phương pháp order promising. Kết quả cần giải thích được nguồn khả dụng, rule áp dụng và schedule lines đã lưu; không chỉ đọc một chữ “Available” hoặc một số stock tổng.

## 1. Mục tiêu và phạm vi

### 1.1. Kết quả cần đạt

Sau bài, người học có thể:

1. Phân biệt stock, cumulative ATP, order quantity, confirmed quantity và delivered quantity.
2. Xác định material availability date từ requested delivery date và lịch scheduling.
3. Kiểm scope của stocks, receipts, requirements và check horizon.
4. Đối chiếu partial, full-later hoặc one-time confirmations.
5. Đọc schedule lines và tránh nhân quantity theo các dòng hiển thị.
6. Phân biệt ATP cơ bản, aATP PAC và các checks/reprocessing khác.
7. Kiểm tác động khi receipts trễ, orders khác đổi hoặc recheck/BOP chạy.
8. Viết expected/actual và evidence cho quantity/date promise trong một snapshot.

### 1.2. Không chọn thuật toán chỉ từ tên app

Bài dùng **SAP S/4HANA Sales**. Trước thực hành, phải xác định deployment/release, availability engine, methods và scheduling được bật cho material/document trong scope.

| Nhóm giải pháp | Câu hỏi cần xác nhận |
|---|---|
| ATP cơ bản trong Sales | Kiểm stock/receipt/requirement nào, tại cấp nào và horizon nào? |
| aATP Product Availability Check — PAC | PAC được kích hoạt ở scope nào và có checks bổ sung không? |
| aATP Product Allocation — PAL | Có giới hạn allocation theo characteristics/time periods không? |
| aATP Supply Protection — SUP | Có quantity được bảo vệ cho nhóm khác không? |
| aATP Backorder Processing — BOP | Khi cung/cầu đổi, confirmations được tính lại bằng run/rules nào? |
| aATP Alternative-Based Confirmation — ABC | Có được đề xuất plant/location/product thay thế không? |
| aATP Supply Creation-Based Confirmation — SBC | Có capability tạo supply qua PP/DS và các điều kiện đi kèm không? |
| Giải pháp ngoài/legacy khác | Engine, integration, ownership và response semantics là gì? |

Danh sách không có nghĩa mọi tenant hỗ trợ hoặc đã bật toàn bộ. Cần chốt entitlement/capability với owner dự án và tài liệu đúng release, không suy từ việc một tile hiển thị. Không lấy tính năng SAP Business One, APO gATP hoặc CPQ thay cho behavior S/4HANA của case.

SAP mô tả aATP trả lời yêu cầu theo material, plant, quantity và material availability date, có thể xét stock/receipts/demand cùng các constraints khác. Đây là cơ sở để chọn phương pháp kiểm, không phải một công thức áp dụng nguyên vẹn cho mọi configuration. [Advanced Available-to-Promise — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/1346535cf2bc410db7215ae85d8e7534.html?locale=en-US).

### 1.3. Scope của bài và fixture

Không có PRACTICE_CONTEXT riêng được cung cấp. Case **ATP207** là dữ liệu học tập giả lập, dùng một material/plant và một order item. Main case cô lập product availability và scheduling; không có PAL, SUP, ABC, SBC, special stock, batch hoặc storage-location restrictions bổ sung.

Bài không hướng dẫn bật tất cả advanced functions. Extensions chỉ chạy khi solution/capability/master data được xác nhận. Không tạo order hoặc thay đổi confirmations của khách thật để hoàn thành bài.

## 2. Các chỉ tiêu phải tách

| Chỉ tiêu | Ý nghĩa | Không tự chứng minh |
|---|---|---|
| Physical stock | Quantity tồn ở trạng thái/phạm vi cụ thể | Tất cả đều có thể hứa cho order mới |
| ATP quantity/profile | Khả dụng cho promising theo scope và thời gian | Hàng đã nhận hoặc đã xuất |
| Requested quantity | Nhu cầu khách đặt | Toàn quantity đã được xác nhận |
| Confirmed quantity | Quantity được hứa tại date theo kết quả check đã lưu | Đã pick, goods issue hoặc delivery tới khách |
| Open/unconfirmed quantity | Phần chưa có confirmation phù hợp tại snapshot | Order đã bị giảm hoặc bị hủy |
| Delivered quantity | Quantity của logistics documents/postings theo definition | Billing/payment đã hoàn tất |
| On-time confirmed quantity | Confirmed quantity đáp ứng date/basis được chốt | Actual on-time delivery đã xảy ra |

Một order item 90 EA có thể được xác nhận đủ tổng 90 nhưng chỉ 50 đúng ngày khách yêu cầu. “Fully confirmed” nếu hiểu theo total quantity không nói đủ về độ đúng hạn.

### 2.1. Quantity confirmation không tạo stock movement

Khi order được xác nhận, hệ thống quản lý promise/requirements/consumption trong ATP theo giải pháp. Nó không tự post goods receipt hoặc goods issue.

Không thêm 90 EA vào tồn vì order confirmed 90. Không giảm physical stock bằng schedule-line confirmation rồi giảm lần nữa khi goods issue.

Một confirmation có thể ảnh hưởng khả dụng của requests tiếp theo. Đây là effect trong promising/requirements, không tự là chứng từ reservation vật lý hoặc quyền sở hữu hàng theo lô.

### 2.2. ATP không phải số dư tồn trong một báo cáo bất kỳ

Cần chọn availability overview/check result đúng engine và checking scope. Stock overview, MRP coverage và ATP profile có thể dùng khác elements, dates hoặc measures.

Một planned receipt có thể xuất hiện trong MRP nhưng bị loại khỏi ATP scope; một quantity có trong kho nhưng bị block hoặc bảo vệ không chắc được hứa cho customer này.

Không đổi số stock nguồn để làm hai báo cáo bằng nhau. Trước hết đối chiếu population, scope, time basis và thuật toán.

### 2.3. Snapshot có giới hạn

Kết quả đúng lúc 09:00 có thể không còn khả thi sau khi receipt bị lùi hoặc order ưu tiên khác được reprocessed. Lưu extraction/check/save timestamps và đối chiếu lại bằng action được thiết kế.

Không khẳng định mọi receipt mới hoặc delayed supply tự cập nhật mọi order confirmation ngay lập tức. Trigger recheck/BOP/integration phải được xác nhận.

## 3. Những ngày cần đọc trong sales order

| Date | Câu hỏi |
|---|---|
| Requested delivery date | Khách muốn nhận hàng khi nào? |
| Material availability date — MAD | Khi nào hàng phải sẵn để bắt đầu các hoạt động cần thiết? |
| Transportation planning date | Khi nào phải bắt đầu bố trí vận chuyển? |
| Loading date | Khi nào bắt đầu loading theo schedule? |
| Goods issue date | Khi nào hàng dự kiến rời bên bán? |
| Confirmed delivery date | Hàng được hứa tới khách ngày nào theo kết quả schedule? |
| Actual goods issue/delivery date | Sự kiện thực tế đã xảy ra khi nào? |

SAP phân biệt các dates và durational activities của delivery/transportation scheduling; calendars và working times có thể làm kết quả khác phép cộng ngày lịch đơn giản. [Delivery and Transportation Scheduling — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/9dbdba53422bb54ce10000000a174cb4.html).

### 3.1. Backward scheduling

Bắt đầu từ requested delivery date, tính ngược về goods issue, loading, material availability và transport planning theo calendars/rules.

ATP kiểm quantity tại **requested MAD** của case, không mặc định tại ngày khách nhận hàng. Stock tới đúng ngày delivery vẫn có thể quá trễ cho picking/loading/transit.

### 3.2. Forward scheduling

Nếu requested MAD không đạt hoặc lịch không khả thi, lấy ngày vật tư có thể sẵn cùng các ràng buộc scheduling để đề xuất confirmed delivery date.

Không đặt confirmed delivery date bằng receipt date. Receipt cần được sử dụng cho picking/loading/transit, và một số receipts còn có goods-receipt processing/quality-release time trước khi đủ điều kiện ATP.

### 3.3. Calendars, working times và cut-off

Plant/shipping point/route/carrier/receiver có thể dùng calendars khác nhau. Cần chốt:

~~~text
Time unit và duration.
Working days/times.
Ngày nghỉ và cut-off.
Time zones của plant/shipping point/ship-to.
Receipt availability start/end-of-bucket.
Relevant scheduling engine.
Ngày quá khứ và automatic forward scheduling behavior.
~~~

Không dùng timezone của người xem để kết luận warehouse timezone sai. Hai màn hình có thể hiển thị cùng thời điểm theo zones khác nhau; cần giữ timestamp/zone trước khi so date.

## 4. Case ATP207: dữ kiện tự chứa

### 4.1. Mã và lịch lab

| Dữ kiện | Giá trị |
|---|---|
| Sales area | S207/D20/V20 |
| Material/plant | MAT207/P207 |
| Shipping point/ship-to | SP207/SH207 |
| Order/item | SO207 / item10 |
| Requested quantity | 90 EA |
| Requested delivery date | W8 |
| Snapshot/order-entry time | W0, trước check của SO207 |
| Sales/base unit | EA, không conversion |
| Scope level | Plant P207 |
| Check horizon | Đủ xét W0–W11, không giả định supply tự sinh sau horizon |
| Delivery policy main | Cho phép split confirmations/partial deliveries theo ca |
| Advanced constraints | Không có PAL/SUP/ABC/SBC trong main |

**Wn** là mốc ngày làm việc thứ n sau W0 của lịch lab. Mỗi bước Wn→Wn+1 là một ngày làm việc; mọi phép tính dùng cùng time-of-day, không có ngày nghỉ/cut-off/time-zone offset trong main. Không map Wn trực tiếp thành ngày lịch mà chưa có factory calendars thật.

### 4.2. Scheduling durations

| Hoạt động | Duration lab |
|---|---:|
| Transit | 2 ngày làm việc |
| Loading | 1 ngày làm việc |
| Pick/pack | 1 ngày làm việc |
| Transportation planning lead time | 2 ngày làm việc, tính ngược từ loading |
| Receipt processing bổ sung | 0; dates supply ở mục 4.3 đã là ngày ATP-eligible |

Từ delivery W8:

~~~text
Goods issue = W8 - 2 = W6.
Loading = W6 - 1 = W5.
Requested MAD = W5 - 1 = W4.
Transportation planning = W5 - 2 = W3.
~~~

Pick/pack và transport planning là hai nhánh chuẩn bị, không cộng nối tiếp thành tổng 6 ngày. Theo durations của fixture, MAD W4 có thể dẫn tới delivery W8; supply sẵn W7 có thể dẫn tới delivery W11 nếu các nhánh planning đều khả thi.

### 4.3. Stock, receipts và prior requirements

Main không có transactions khác ngoài bảng. Tất cả quantities và dates đã được scope owner xác nhận:

| Mốc | Element | Quantity | Treatment trong fixture |
|---|---|---:|---|
| W0 | Physical unrestricted stock | +70 EA | Starting stock |
| W0 | Buffer 20 EA không được hứa cho SO207 | −20 EA khỏi usable starting capacity | Đã xác nhận loại khỏi khả dụng của fixture |
| W0 | Existing requirement OLD-A | −30 EA | Đã nằm trong ATP scope |
| W4 | PO207 receipt usable | +50 EA | Được tính từ đầu bucket W4 |
| W4 | Existing requirement OLD-B | −20 EA | Đã nằm trong profile |
| W7 | PROD207 receipt usable | +60 EA | Được tính từ đầu bucket W7 |
| W7 | Existing requirement OLD-C | −10 EA | Đã nằm trong profile |

“Buffer 20” là điều kiện lab, không khẳng định mọi safety-stock field luôn bị trừ hoặc có cùng configuration semantics. Người thực hành phải map bằng actual scope/policy và evidence của môi trường.

PO207/PROD207 là receipts đã được planning owner xác nhận ngày **sẵn cho ATP** trong fixture, không chỉ là supplier promised delivery date hoặc production-order start date. Không cộng lại goods receipt và open receipt cho cùng phần đã được nhận.

### 4.4. Cumulative profile trước SO207

~~~text
W0:
70 - 20 - 30 = 20 EA.

W4:
20 + 50 - 20 = 50 EA.

W7:
50 + 60 - 10 = 100 EA.
~~~

Đây là sổ tính của fixture với elements đã chốt. Không dùng nó như công thức đầy đủ cho mọi ATP engine, negative ATP, special stock, buckets hoặc constraints.

Không có future dip khác trong horizon của case. Vì vậy, main có thể phân bổ 50 tại requested MAD W4 và 40 tại W7 mà vẫn tôn trọng prior requirements.

### 4.5. Expected main confirmation

| Phần | Confirmed quantity | MAD | Loading | Goods issue | Delivery |
|---|---:|---|---|---|---|
| Đúng hạn | 50 EA | W4 | W5 | W6 | W8 |
| Muộn | 40 EA | W7 | W8 | W9 | W11 |
| Tổng | 90 EA | | | | |

Transportation planning cho hai phần lần lượt W3 và W6 theo durations lab.

Expected:

~~~text
Order quantity: 90 EA.
Total confirmed: 90 EA.
Confirmed by requested delivery W8: 50 EA.
Confirmed late W11: 40 EA.
Unconfirmed trong main sau chọn split proposal: 0 EA.
Physical stock không đổi chỉ vì confirmation.
Residual cumulative capacity tại W7 sau SO207: 10 EA.
~~~

Các rows là kết quả nghiệp vụ kỳ vọng, không bắt buộc SAP lưu đúng hai physical schedule-line rows với ordered/confirmed fields giống bảng. Cần đọc actual schedule-line representation để không cộng trùng.

### 4.6. Main chưa có tài chính

Không có pricing, goods issue, billing, FI hoặc payment trong main. Confirmation không tạo revenue/receivable và không chứng minh tồn kho/COGS đã ghi sổ.

Nếu dự án mở fulfillment extension, cần source delivery/material/FI evidence và scope riêng; không dùng ATP PASS làm bằng chứng accounting PASS.

## 5. Chốt giải pháp, check relevance và nguồn dữ liệu

### 5.1. Checklist trước khi tính

~~~text
Material/plant và UoM:
Sales document type/item category/schedule-line category:
Requirements type/class và check relevance:
Checking group và checking rule:
Availability engine/basic hoặc aATP:
Enabled check methods và thứ tự/constraints:
Plant/storage-location/batch/special-stock scope:
Stocks/receipts/requirements được tính:
Check horizon/replenishment lead time:
Receipt dates/processing times/bucket availability:
Scheduling method/calendars/durations:
Delivery agreements và confirmation selection:
Existing confirmations/requirements và timestamp:
~~~

Checklist là dữ liệu cần xác nhận; tên field/công cụ có thể khác theo solution/release. Không nhập các mã standard từ trí nhớ để thay actual configuration.

### 5.2. Availability check và transfer of requirements

Hai câu cần kiểm riêng:

1. Order/item có được check và tạo confirmation theo scope không?
2. Nhu cầu/confirmation đó có được đưa tới cơ chế planning/availability liên quan đúng cách không?

Một order không chạy check không được coi là “available vô điều kiện”. Một order có schedule line cũng chưa chứng minh requirements đã được chuyển/consumed đúng nơi.

Đọc item/schedule/requirements controls và logs để xác định action thực sự đã chạy. Presence của material master field không chứng minh mọi document types đều sử dụng check đó.

### 5.3. Checking group, checking rule và scope

Material/plant context, checking group/rule và document context giúp xác định scope thực tế. SAP mô tả scope quy định stocks, receipts, issue elements và requirements được xét, cùng handling của horizon/buckets và các scenarios khác. [Scope of Availability Check — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/d0960a564b52fb37e10000000a44147b.html).

Không chỉ ghi “include PO” trên thiết kế. Cần nêu loại/category, trạng thái, relevant date và phần open quantity nào được tính.

Nếu scope của order khác scope của simulation hoặc delivery check, kết quả có thể khác. Trước hết phải so cùng inputs/rules.

### 5.4. Master data của ATP207

| Nhóm | Expected trong main |
|---|---|
| Material/plant | MAT207/P207 có check-relevant data hợp lệ |
| Sales/requirements | SO207 / item10 và schedule lines relevant theo mô hình |
| Delivering plant | P207, không tự dùng stock plant khác |
| Shipping point/route | SP207 và route/durations của fixture |
| Ship-to/calendar | SH207 và lịch lab |
| UoM | EA, không conversion |
| Receipts | PO207 50@W4, PROD207 60@W7 usable theo scope |
| Prior demand | OLD-A/B/C đã được tính một lần |
| Horizon | Không full-confirm do giả định replenishment trong main |
| Constraints | Không PAL/SUP/ABC/SBC trong main |

Nếu stock P208 có 90 nhưng main yêu cầu P207 và không có ABC/cross-plant process, không cộng P208 vào khả dụng của P207.

### 5.5. Planned supply khác physical receipt

PO receipt 50 tại W4 là kỳ vọng cung theo planning. Nó chỉ trở thành physical stock khi goods receipt thực tế được post. Production receipt 60 tương tự.

Nếu PO delay nhưng ngày ATP usable chưa cập nhật hoặc recheck chưa chạy, confirmation dựa trên dữ liệu cũ có thể không còn thực hiện được. Owner supply phải giữ dates/status cập nhật; Sales không tự sửa stock quantity để giữ lời hứa cũ.

Nếu PO 50 đã received 20, profile cần tránh cộng cả stock 20 và open receipt 50 cho cùng phần supply. Phần open receipt phải phản ánh actual remaining và source status theo scope.

## 6. Kiểm cumulative ATP bằng timeline

### 6.1. Sổ tính trước order

| Mốc | Khả dụng đầu/biến động | Cumulative trước SO207 |
|---|---|---:|
| W0 | 70 stock −20 buffer −30 OLD-A | 20 |
| W4 | +50 PO207 −20 OLD-B | 50 |
| W7 | +60 PROD207 −10 OLD-C | 100 |

Không cộng cumulative values 20+50+100 thành 170. Chúng là số dư tại các mốc, không phải ba nguồn supply độc lập.

~~~text
Stock 70 + receipts 50+60 = 180.
Buffer 20 + old requirements 30+20+10 = 80.
Khả dụng cumulative cuối trước SO207 = 100.
SO207 consumes confirmation capacity 90.
Residual cuối = 10.
~~~

“Consumes” và “capacity” ở đây mô tả sổ ATP của fixture, không chứng minh resource production capacity hoặc physical reservation mới.

### 6.2. Vì sao không xác nhận 70 ở requested date?

Stock 70 bỏ qua buffer 20 và OLD-A 30. Tại W4 còn có receipt 50 và OLD-B 20, nên available profile cho request tại mốc đó là 50.

Requested delivery W8 cần MAD W4. PROD207 ở W7 quá trễ cho phần giao W8 trong durations lab, dù receipt xảy ra trước delivery W8 một ngày làm việc.

Không dùng toàn 100 cumulative ở W7 để xác nhận 90 tại W8. Quantity và date phải được đánh giá cùng nhau.

### 6.3. Tương lai có requirement khác phải được giữ

ATP thật không luôn là phép tính chỉ nhìn số dư tại ngày request. Future requirements/receipts và thuật toán cumulative/protection có thể ảnh hưởng quantity được hứa sớm.

Main đã loại future dips khác để phép tính rõ. Nếu có requirement lớn tại W6 trước receipt W7 trong extension, cần đọc actual profile và check method; không áp nguyên expected 50 của main.

Không xác nhận dựa trên stock hiện tại rồi bỏ qua demand đã nằm trong cùng scope.

### 6.4. Own requirement trong create và change

Khi tạo SO207 mới, prior profile chưa chứa SO207. Khi change/recheck, hệ thống xử lý current requirement/confirmation theo semantics của engine.

Không lấy profile đã trừ SO207 90 rồi trừ thêm 90 lần nữa để kết luận ATP âm. Cũng không cộng lại toàn confirmation của order mà bỏ qua phần đã delivered hoặc assignments đang có.

Đọc order context, check result và logs hỗ trợ create/change. Query availability độc lập có thể khác check-in-order nếu không có cùng own-requirement context.

### 6.5. Concurrency và temporary assignments

Hai users có thể xem cùng snapshot trước khi save. Proposal cho cả hai chưa chứng minh cả hai có confirmation persisted.

Clone CONCUR207 có usable supply 100, hai orders mỗi 90 kiểm gần đồng thời. Requirement là không persist confirmations tổng 180 trên nguồn 100 khi không có supply/constraints cho phép.

Đọc saved results, locks/temporary assignments và rechecks theo solution. Không lấy hai screenshots “90 available” trước commit làm evidence tổng 180 hợp lệ. Dùng materials/orders lab riêng và quyền đã được giao.

## 7. Lựa chọn confirmation khi thiếu một phần

### 7.1. Main split proposal

Kết quả 50@delivery W8 và 40@delivery W11 tận dụng supply hiện tại/future receipts theo scope.

Khi chọn proposal:

- Requested quantity vẫn 90.
- Requested delivery vẫn W8 theo nhu cầu gốc, trừ action thay đổi có chủ đích.
- Confirmed quantities/dates phản ánh hai phần.
- Customer communication phải nói rõ 50 đúng hạn, 40 muộn.
- Main không còn unconfirmed balance sau khi toàn 90 đã có dates.

Không chỉ ghi “confirmed 90” rồi gửi một ngày W8 cho customer.

### 7.2. Full-later clone

FULL207 dùng cùng supply profile nhưng khách chỉ nhận một lần đủ 90. Fixture chọn full-delivery proposal sớm nhất:

~~~text
Requested 90 @ W8.
Cumulative sufficient 100 tại MAD W7.
Confirm 90 với MAD W7.
Delivery W11.
Không split 50 @ W8.
~~~

Tổng confirmed vẫn 90 nhưng on-time quantity ở requested W8 là 0 theo định nghĩa clone.

Customer agreement thay đổi promise dù supply không đổi. Không sửa PO/production dates để ép full 90 @ W8 khi nguồn chỉ 50 tại MAD W4.

### 7.3. One-time clone

ONCE207 chỉ nhận proposal một lần tại requested date, không lấy later-delivery options trong action này:

~~~text
Requested 90 @ W8.
Confirm 50 @ W8.
Phần 40 chưa có confirmation trong clone.
Order quantity vẫn 90 trừ khi business quyết định giảm/hủy.
~~~

SAP mô tả delivery options như one-time requested-date confirmation, full-later và proposals theo availability settings. Policy proposal và delivery agreements cần được chốt, không tự lấy lựa chọn đầu màn hình. [Delivery Options — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/7ddf05566d667c65e10000000a44147b.html).

Không giảm order 90 xuống 50 chỉ vì 50 được xác nhận. Giảm nhu cầu cần customer/business authorization và source change history.

### 7.4. Không có đủ future supply

NO-FUTURE207 loại cả PO207/PROD207 khỏi eligible supply, giữ stock/buffer/OLD-A. Không có OLD-B/C trong clone để cô lập shortage.

~~~text
Usable initial 20.
Requested 90 @ W8.
Confirm 20 @ W8 theo partial policy.
Remaining 70 chưa có future date.
Không replenishment-horizon assumption.
~~~

Không tự hứa remaining 70 ở W11 bằng ngày future receipt của main đã bị loại.

### 7.5. Complete order và partial item khác nhau

Single-item full-later option khác header complete-delivery agreement của một order nhiều items. Một item đủ nhưng item khác thiếu có thể làm fulfillment chờ đồng bộ theo policy.

Extension nhiều items phải nêu:

~~~text
Mỗi item requested/confirmed profile.
Header complete-delivery indicator.
Item partial-delivery agreement.
Delivery groups nếu có.
Max partial deliveries/tolerances theo scope.
Cách chọn common date.
Actual persisted schedule lines.
Delivery creation result.
~~~

Không lấy checkbox trong customer master làm bằng chứng order hiện tại vẫn dùng nó; user/source document có thể đã có value khác.

## 8. Schedule lines và actual readback

### 8.1. Đọc ordered và confirmed fields đúng

Hệ thống có thể giữ schedule line gốc với requested quantity/date và thêm confirmation lines. Số rows vật lý có thể nhiều hơn số delivery portions nghiệp vụ.

Ví dụ chỉ minh họa cách đọc:

~~~text
Requested demand row: 90 @ W8.
Confirmed portions: 50 @ W8 và 40 @ W11.
~~~

Nếu export lặp requested 90 trên confirmation rows, không SUM thành 180. Chọn requested measure đúng grain; confirmed total là 90.

### 8.2. Fields nên đọc

| Nhóm | Nội dung |
|---|---|
| Item | Order/item, material, plant, ordered quantity/UoM |
| Request | Requested delivery date/quantity và relevant request/MAD |
| Confirmation | Confirmed quantity/date, MAD/GI/loading dates |
| Scope | Engine/check methods/rule/level |
| Agreements | Partial/complete delivery, delivery group/tolerances |
| Controls | Fixed-date/quantity settings hoặc locks nếu dùng |
| History | Check/save/recheck/BOP times và source changes |
| Follow-on | Delivery quantity/status nếu extension đã chạy |

Dùng released data/capability được cấp; không suy ý nghĩa chỉ từ field tên “date”.

### 8.3. Fixed date/quantity không bảo đảm vật lý

Nếu dùng cơ chế giữ dates/quantities hoặc exclude confirmations khỏi reprocessing, phải hiểu scope và side effects. Không bật fixed flags để che delayed receipt hoặc để tests luôn “giữ nguyên”.

Chốt owner, lý do, recheck behavior và cách theo dõi. Confirmation giữ nguyên do rule không nghĩa supply vẫn đủ hoặc delivery thực hiện được đúng date.

### 8.4. Save khác proposal

Kiểm sau action:

1. User chọn proposal nào?
2. Order save/commit thành công chưa?
3. Actual schedule lines giữ quantities/dates nào?
4. Có subsequent recheck/enhancement đổi kết quả không?
5. Response có đúng order/item/version?
6. Có error/incompleteness/block riêng không?

Simulation 90 không thay saved confirmation 50+40. Order save thành công không chứng minh check đã chạy nếu item không relevant.

## 9. Scheduling và promise date

### 9.1. Backward calculation

~~~text
Requested delivery W8.
Transit 2 → goods issue W6.
Loading 1 → loading W5.
Pick/pack 1 → material availability W4.
Planning lead 2 từ loading W5 → transportation planning W3.
~~~

Nhánh planning không trừ thêm vào MAD; đó là hoạt động chuẩn bị song song theo duration riêng.

SAP mô tả backward calculation theo transport/loading/pick-pack và planning lead time, có xét calendars. [Scheduling of Dates for the Product Availability Check — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/2a22645473c50d4ee10000000a423f68.html?locale=zh-CN&state=PRODUCTION&version=2608.500).

### 9.2. Forward calculation của phần muộn

Supply cho phần 40 sẵn tại W7:

~~~text
MAD W7 → pick/pack 1 → loading W8.
Loading W8 → loading duration 1 → GI W9.
GI W9 → transit 2 → delivery W11.
Transportation planning W6 cho loading W8.
~~~

W6 còn trong tương lai so với entry W0 nên planning khả thi trong fixture. Nếu order nhập tại W7, planning/cut-off có thể đẩy dates khác; không giữ expected W11 khi current time thay đổi mà chưa reschedule.

### 9.3. Lịch thật khác Wn của lab

Khi chuyển sang ngày thực:

- Map Wn qua factory calendars/working times.
- Kiểm receipt usable timestamps.
- Kiểm ship-to receiving calendar nếu solution dùng.
- Kiểm route/shipping-point durations.
- Kiểm start/end-of-bucket hoặc cut-off logic.
- Đọc scheduling log khi có.
- Ghi dates/time zones trước/sau calculation.

Không suy một ngày trễ là lỗi ATP nếu calendars giải thích đúng. Cũng không dùng “calendar issue” để bỏ qua route duration sai.

### 9.4. Scheduling khác production capacity planning

PAC dựa trên supply được scope tính không tự chứng minh resource capacity, components hoặc procurement feasibility của planned receipt.

Nếu cần capability check tạo supply và xét PP/DS, đó là SBC/PPAC-related scope riêng được hỗ trợ. Không gọi mọi planned receipt là cam kết sản xuất chắc chắn hoặc thêm capacity check vào main ATP207.

### 9.5. External scheduling/BPS

Một số implementations dùng Business Process Scheduling hoặc scheduling tích hợp khác. Giữ schema/activity durations, calendars, entry-point date/time và response mapping của engine đó.

Không lấy công thức basic scheduling để kết luận BPS/TM result sai khi process schema khác. Vẫn phải chứng minh date chain và quantity/date promise đúng requirement.

## 10. aATP PAC và các constraints bổ sung

### 10.1. PAC là bước kiểm product availability

PAC xác định quantity/date đáp ứng requirement theo supply/demand và scope. Scheduling chuyển giữa các dates logistics.

SAP mô tả PAC xét scope, scheduling, check levels và horizon. Khi kết quả khác mong đợi, giữ check result/method/level thay vì chỉ đọc stock total. [Product Availability Check — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8308e6d301d54584a33cd04a9861bc52/86990a56d448792de10000000a44538d.html).

Một order đủ physical stock vẫn có thể bị constraint khác hạn chế. Không sửa stock để chữa PAL hoặc SUP.

### 10.2. Product Allocation

PAL dùng allocation quantities cho characteristic combinations/time periods, giúp phân phối nguồn hạn chế cho các nhóm như customers/regions theo policy. [Product Allocation — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/cfc8aa5747c46c10e10000000a441470.html?locale=en-US).

Clone **PAL207**, độc lập với main:

~~~text
Requested 90@delivery W8.
PAC supply đủ 90 tại MAD W4.
Allocation remaining của combination/period phù hợp: 30.
Không borrowing/forward allocation hoặc period khác cho phần dư.
Partial confirmation được phép.
Expected cuối: 30@W8, 60 chưa xác nhận.
~~~

Evidence cần:

- Product/plant assignment và validity.
- Characteristics thực tế của request.
- Sequence/constraint/period được chọn.
- Planned/consumed/remaining allocation.
- PAC result và final constrained result.
- Actual saved confirmations.

Không gọi 60 là “thiếu hàng trong kho” nếu PAC đủ 90 nhưng allocation chỉ 30. Không tăng allocation tùy ý khi policy giới hạn 30 là đúng.

### 10.3. Supply Protection

SUP bảo vệ quantity của material/plant theo characteristics và priority/protection design. Request không thuộc nhóm được bảo vệ có thể không tiêu hết supply nhìn thấy trên kho. [Supply Protection — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/c4b704762cbd4611a3ee2dc00c7a7277.html).

Clone **SUP207**, độc lập:

~~~text
Usable supply trước protection: 90 tại MAD W4.
Current request: 90.
25 được bảo vệ cho nhóm khác, request này không được sử dụng.
Không future supply/protection release trong horizon.
Expected: 65@delivery W8, 25 chưa xác nhận.
~~~

Không cộng buffer 20 của main vào clone này; SUP207 có opening/profile riêng.

PAL và SUP không phải hai tên của cùng field. Nếu cùng bật, đọc interaction, characteristics, consumption và final methods. Không lấy minimum của các số trên hai màn hình bất kỳ làm công thức chung khi periods/method semantics khác.

### 10.4. Alternative-Based Confirmation

ABC có thể xét alternative plant, storage location hoặc product theo rules để cải thiện promise. Cần kiểm substitution/master rules và tác động lên order, không chỉ date sớm hơn. [Alternative-Based Confirmation — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/61ce286def63461487ee039b7c375070.html).

Clone **ABC207**:

~~~text
Requested MAT207/P207, 90@delivery W8.
P207 không eligible supply trong clone.
Alternative P208 được phép, có 90 usable tại W3.
P208 durations: pick 1, load 1, transit 3 ngày làm việc.
Planning lead 2 từ loading.
MAD W3 → loading W4 → GI W5 → delivery W8.
Expected proposal: 90 từ P208 @ delivery W8.
~~~

Kiểm thêm:

- Alternative hợp lệ cho customer/product/process.
- Plant/location/product cuối và item/subitem representation.
- UoM/conversion nếu thay product.
- Route/shipping point/calendars của alternative.
- Price/freight/tax/organization impacts trong scope.
- Selected proposal, save và downstream source.

Không giữ P207 trong report khi actual order dùng P208. Không cho customer nhận substitute product mà thiếu chấp thuận theo policy.

### 10.5. Supply Creation-Based Confirmation

SBC tích hợp PP/DS để kiểm và có thể tạo supply cho phần thiếu theo method/setup được hỗ trợ. Không phải mọi PAC tự sinh production order. [Outlining Supply Creation-Based Confirmation — SAP Learning](https://learning.sap.com/courses/exploring-aatp-in-sap-s-4hana/outlining-supply-based-confirmation-sbc-).

Fixture SBC cần:

~~~text
Supported release và check method.
PP/DS master/planning version/heuristics.
Components/resources và planning rules.
Procurement/supply-creation possibilities.
Generated proposals/IDs/quantities/dates.
Confirmation dựa trên supply nào.
Planning vs firm execution status.
Recheck/BOP behavior của supported scenario.
~~~

Planned order/purchase requisition được tạo chưa phải hàng đã sản xuất/mua xong. SBC confirmation không là bằng chứng receipt thực tế.

Main không SBC. Không tự tạo supply để đổi phần 40 từ W11 thành W8.

### 10.6. Theo dõi solution thật

Final confirmation cần trả lời:

~~~text
PAC result?
PAL/SUP có hạn chế?
ABC có thay location/product?
SBC có tạo supply?
Scheduling engine và dates?
BOP/manual reprocessing đã đổi kết quả lúc nào?
~~~

Không dùng một status tổng để che method đang hạn chế request. Không tuyên bố mọi methods luôn chạy cùng thứ tự trong mọi release/configuration.

## 11. Thay đổi cung/cầu và recheck

### 11.1. Delay clone từ main

**DELAY207** bắt đầu từ main confirmations đã lưu. Tại W1, planning owner lùi PO207 usable date từ W4 sang W6, giữ các elements khác.

Profile trước khi xét lại own SO207:

| Mốc | Calculation | Cumulative |
|---|---|---:|
| W0 | 70−20−30 | 20 |
| W4 | 20−20 OLD-B, chưa có PO | 0 |
| W6 | +50 PO207 | 50 |
| W7 | +60 PROD207−10 OLD-C | 100 |

Theo partial policy/calendars lab, expected sau successful recheck:

~~~text
Không còn quantity đúng requested delivery W8.
50 tại MAD W6 → delivery W10.
40 tại MAD W7 → delivery W11.
Total confirmed vẫn 90.
On-time confirmed: 0.
Residual cumulative cuối: 10.
~~~

Đây là kết quả cần kiểm sau reprocessing. Chỉ sửa receipt date mà chưa recheck không chứng minh order đã cập nhật.

### 11.2. Không giả định confirmations tự đổi

Nguồn thay đổi có thể gồm PO/production delay/cancel, GR, quality release, stock status, order khác tăng/giảm, delivery requirements, allocation/protection, route/calendar hoặc alternative eligibility.

Cần thiết kế trigger/recheck job/process và owner. Không hứa customer date mới chỉ từ stock query nếu saved order chưa phản ánh kết quả.

Giữ source-change time, check time và actual schedule-line update time. Nếu chưa có trigger hỗ trợ tự động, phải có operational reprocessing được chỉ định.

### 11.3. Backorder Processing

SAP mô tả BOP xem xét lại confirmations khi supply/demand thay đổi, như delayed production hoặc customer ưu tiên tăng quantity. Confirmations cũ có thể vượt khả dụng mới nếu không được xử lý. [Backorder Processing — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/73a1a457ef816b10e10000000a441470.html).

Clone **BOP207**, độc lập:

~~~text
Supply initial: 100 tại MAD W4.
Order A confirmed: 60@delivery W8.
Order B confirmed: 40@delivery W8.
Supply giảm còn 80, không future supply.
Priority policy:
  Giữ 60 cho A trước.
  Còn lại cho B.
Expected active result:
  A 60@W8.
  B 20 @ W8 và 20 unconfirmed.
  Total confirmed: 80.
~~~

Tên strategy/segment/variant thực tế phải map theo solution. Đây là business expected, không hướng dẫn chọn một strategy code từ trí nhớ.

### 11.4. Simulation khác active run

BOP simulation cho proposal, chưa chứng minh persisted schedule lines đã đổi.

Giữ:

~~~text
Run ID/variant/filter/segment/priorities.
Simulation hay active.
Material/plant/orders scope.
Start/end time.
Before/after confirmations.
Exceptions/locks/failed documents.
Published/updated target references.
Customer communication cần thiết.
~~~

Không chạy BOP rộng trên orders khác để chữa một order lab. Dùng selection nhỏ được giao và đối chiếu được.

### 11.5. Interactive/manual changes

Interactive backorder processing hoặc manual changes vẫn có checks/limits và publish semantics của solution.

SAP mô tả IBOP có thể gọi PAC/PAL để kiểm manual changes, với temporary quantity assignments trước publish. Value trong phiên thao tác chưa chắc đã dùng được ở transaction khác. [Interactive Backorder Processing and aATP Check Methods — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/0c69b09fe6944397a2c0875775b1080b.html).

Không tăng confirmed quantity thủ công để né constraints/shortage. Nếu có authorized override, cần source decision và impact/residual evidence.

### 11.6. Horizon và replenishment lead time

Một số setups cho confirmations dựa trên replenishment lead time/check horizon, khác xác nhận theo firm receipt cụ thể.

Khi order confirm sau horizon nhưng overview không có receipt tương ứng, kiểm horizon policy trước khi gọi là stock error. Ghi rõ assumption và planning responsibility.

Không dùng “hệ thống xác nhận” làm bằng chứng đã có PO/production order. Main không tạo supply assumption sau horizon; toàn 90 nối về profile đã cho.

### 11.7. Past-due receipts và data freshness

Planned receipt quá hạn nhưng chưa GR có thể còn ở source; treatment phụ thuộc scope/handling.

Kiểm source status/remaining/date và latency. Không coi receipt quá hạn là unrestricted stock. Không trừ/cộng hai lần khi đã partial GR.

Nếu planning source ở hệ thống ngoài, giữ replication time/queue/errors và target snapshot. Engine có thể tính đúng trên dữ liệu stale trong khi end-to-end promise chưa đạt freshness requirement.

## 12. Availability, delivery và customer commitment

### 12.1. Confirmation khác giao thực tế

Main confirmed 50 @ W8 không nghĩa delivery 50 đã tạo/pick/GI. Execution còn có blocks/logistics hoặc changed availability.

Extension cần:

~~~text
Schedule lines và delivery relevance.
Due-list selection/date.
Delivery/credit blocks nếu relevant.
Created delivery quantity/recipient.
Picking/packing/warehouse execution.
Actual goods issue.
Actual delivery/proof theo scope.
~~~

Không sửa confirmation để report OTIF đẹp khi hàng thực tế đã trễ.

### 12.2. Recheck ở delivery

Delivery có thể dùng rule/scope khác order. So sánh context/own-requirement handling khi kết quả khác.

Không giữ sales requirement và delivery requirement như hai demands độc lập cho cùng phần hàng nếu process chuyển nhu cầu giữa documents.

Nếu delivery chỉ được 40 thay 50, tìm source change/block/quantity rule. Không giảm ordered quantity 90 để che thiếu 10 của phần đã hứa.

### 12.3. Customer communication

Promise cần quantity/date và version:

~~~text
SO207 / item10 ordered 90, requested W8.
Confirmation version/time:
  50 giao W8.
  40 giao W11.
Customer acceptance của proposal.
Thay đổi sau đó và ai thông báo.
~~~

Sau DELAY207, phần 50 chuyển W10 cần thông báo theo policy khi kết quả đã được lưu. Không gửi confirmation cũ chỉ vì total 90 không đổi.

### 12.4. Unconfirmed không tự là cancellation

Remaining unconfirmed là thiếu promise, không tự là rejection/cancellation. Nếu customer chỉ mua 50, đổi ordered quantity/rejection theo quy trình và release requirements đúng.

Khách chấp nhận full-later 90@W11 không nghĩa đã short-ship 40 trước khi delivery. Promising outcome khác shipping outcome.

## 13. Báo cáo và đối chiếu quantities/dates

### 13.1. Metrics main

~~~text
Requested: 90.
Total confirmed: 90.
On-time confirmed: 50.
Late confirmed: 40.
Unconfirmed: 0.
On-time confirmation ratio: 50/90 ≈ 55,56%.
Total confirmation ratio: 90/90 = 100%.
Actual delivered trong main: 0.
~~~

Đây là confirmation metrics, không phải actual delivery performance.

FULL207 total confirmation 100% nhưng on-time 0%; ONCE207 on-time 50 và unconfirmed 40. Một chỉ tiêu tổng không đủ.

### 13.2. Date basis và denominator

Chốt:

- Requested date gốc hay latest customer-agreed date?
- Confirmed delivery hay GI/MAD?
- Snapshot trước/sau BOP/change?
- Original/current/net-open quantity?
- Rejected/canceled/delivered portions?
- UoM/material conversions?
- Portion-level hay item-level all-or-nothing measure?

Không đổi requested thành confirmed date rồi báo 100% on-time mà thiếu agreement/history.

### 13.3. Không cộng snapshot hoặc repeated measures

Cumulative ATP 20/50/100 không cộng thành 170. Requested 90 lặp trên hai rows không thành 180. Before và after confirmations 90 không thành 180 demand.

Khi join schedule lines với stock/receipt rows/check-method results, giữ measure grain. PAL/PAC intermediate results không phải hai promises được cộng.

### 13.4. Khóa cần giữ

~~~text
Order/item/schedule-line hoặc requirement key.
Material/plant/location/batch scope.
Requested/confirmed quantity và UoM.
Requested/confirmed MAD/GI/delivery dates.
Check method/group/rule/scope.
Receipt/requirement document/item.
Allocation/protection/alternative references.
BOP/recheck run/version/time.
Check/save/extraction timestamps và timezone.
~~~

Không join toàn orders/receipts bằng material ID đơn lẻ. Nhiều storage locations và nhiều schedule dates có thể tạo cross join làm quantity nhân lên.

### 13.5. Current profile khác historical promise

Overview hiện tại không tự tái tạo inputs của check cũ nếu source dates/status/priorities đã đổi.

Lưu snapshot/evidence lúc test hoặc availability change logs nếu được hỗ trợ. Không dùng current stock 10 sau nhiều orders để kết luận initial confirmation 50 @ W8 sai khi inputs ban đầu khác.

Kết luận cần rõ: “hợp lệ theo profile lúc kiểm” hoặc “chưa cập nhật theo supply mới”, kèm references và timestamps.

## 14. Chẩn đoán sai lệch

### 14.1. Đi từ inputs tới final confirmation

| Triệu chứng | Kiểm trước | Tránh sửa sai |
|---|---|---|
| Kho 70 nhưng chỉ confirm 50 đúng hạn | Scope, prior demand, buffer, requested MAD | Tăng stock để khớp order |
| Có receipt trước delivery nhưng vẫn trễ | Receipt usable date so với MAD, scheduling durations | Đặt delivery date bằng receipt date |
| Order không chạy check | Check relevance/master/item/schedule controls | Coi tự động đủ hàng |
| MRP có supply nhưng ATP không tính | Scope/category/status/date/level | Nạp thêm receipt trùng |
| Full quantity nhưng khách vẫn nhận trễ | On-time vs total confirmed và date basis | Báo 100% đúng hạn chỉ từ total |
| PAL hạn chế dù supply đủ | Combination/period/consumption/sequence | Sửa stock để chữa allocation |
| SUP hạn chế request | Protection group/priority/quantity | Xóa prior orders không liên quan |
| ABC đổi plant | Allowed alternative và saved target/subitems | Report vẫn gán original plant |
| Supply delay mà order không đổi | Recheck/BOP trigger/time/results | Sửa confirmation text trên output |
| BOP simulation đúng, order cũ | Active/publish state và target readback | Coi run finished là update thành công |
| Recheck trừ order hai lần | Own-requirement context và effective demand | Xóa source requirements tùy ý |
| Confirmation vượt nguồn sau concurrent actions | Commit/temporary assignments/locks | Dùng hai proposals làm proof |
| Date lệch một ngày | Calendar/timezone/cut-off/bucket | Đổi requested date để che sai |
| Quantity nhân theo schedule rows | Grain/ordered vs confirmed fields | Giảm ordered quantity để report khớp |
| Order confirm sau horizon, không thấy receipt | Horizon/replenishment assumption | Báo đã có PO/production order |
| Delivery ít hơn confirmation | Execution check/scope/block/source changes | Giảm demand để che thiếu |
| Calendar/master đổi làm dates khác | Source version/context/recheck history | Giữ expected cũ bất chấp inputs mới |

### 14.2. Mẫu phân tích nguyên nhân

~~~text
Case/clone và snapshot:
Requested quantity/date:
Requested MAD và calculation:
Solution/check methods/scope:
Eligible stock/receipts/requirements:
Horizon/constraints:
Delivery agreement/proposal đã chọn:
Expected confirmed portions:
Actual persisted portions:
Điểm khác đầu tiên:
Source changes và run/check times:
Owner dữ liệu/cấu hình/nghiệp vụ:
Bước xử lý và tiêu chí đóng:
Evidence:
~~~

Không chỉ ghi “ATP sai”. Chỉ ra ví dụ: “receipt PO207 usable W6 nhưng profile/check tại W1 vẫn dùng W4” hoặc “PAL combination chỉ còn30 nên final confirmation30, PAC không thiếu supply”.

### 14.3. Explained khác resolved

Nếu DELAY207 đã giải thích được dates cũ nhưng order vẫn50 @ W8, issue chưa resolved. Cần reprocessing và actual schedule-line readback.

Nếu FULL207 đúng90@W11 theo complete-delivery agreement, đó là explained valid result; không cần đổi supply chỉ để có cùng dates với main split.

Một workaround không có nguồn cung thật hoặc business authorization chưa phải correction hợp lệ. Không bật horizon/ignore constraints chỉ để tests hết shortage.

## 15. Runbook kiểm chứng ATP207

### 15.1. Chuẩn bị

~~~text
Environment/product/deployment/release:
Solution và enabled methods:
Material/plant/UoM:
Order/item/schedule relevance:
Checking group/rule/scope:
Stock/receipt/requirement IDs và quantities:
Usable dates/bucket/cut-off:
Horizon/replenishment handling:
Scheduling/calendar/durations/timezone:
Delivery agreements:
Prior commitments/own-request context:
Roles và allowed actions:
Expected quantity/date portions:
Snapshot/check/save times:
~~~

Dùng material/plant và orders test được giao. Không đổi scopes rộng hoặc chạy BOP trên production để tạo bộ số đẹp cho bài.

### 15.2. Kiểm baseline

1. Xác nhận stock 70 và buffer 20 của fixture, không suy từ default safety-stock semantics.
2. Xác nhận OLD-A 30, OLD-B 20, OLD-C 10 được tính một lần.
3. Xác nhận PO207 50 usableW4 và PROD207 60 usableW7.
4. Kiểm không có other receipts/demands/constraints trong main.
5. Đối chiếu cumulative20/W0,50/W4,100/W7.
6. Chốt requested delivery W8, backward dates và requested MAD W4.
7. Kiểm main partial-delivery policy.
8. Giữ baseline trước khi SO207 được lưu.

Nếu source numbers khác, không sửa lén fixture trong report. Ghi mismatch và chuẩn bị dữ liệu lab theo quyền hoặc đánh BLOCKED.

### 15.3. Chạy main order check

1. Tạo/đọc SO207 item90EA đúng plant/ship-to.
2. Xác nhận requested delivery W8.
3. Trigger availability check bằng action của solution.
4. Đọc profile/method results và proposals.
5. Chọn split50 @ W8+40 @ W11 theo fixture.
6. Save, lấy actual order/item references.
7. Mở lại schedule lines và dates.
8. Đối chiếu total 90/on-time 50/late 40.
9. Kiểm residual capacity10 trong horizon đúng own-requirement context.
10. Ghi rõ chưa delivery/GI/billing/FI/payment.

Không đánh PASS chỉ vì proposal đúng trước save. Không đổi requested quantity90 xuống50 để né phần muộn.

### 15.4. Chạy recheck/delay

1. Clone baseline/source theo scope DELAY207.
2. Giữ confirmations trước change.
3. TạiW1, ghi PO usable date đổi W4 → W6.
4. Đọc profile mới0@W4,50@W6,100@W7 trước own-order reallocation.
5. Thực hiện recheck được hỗ trợ.
6. Kiểm persisted50@W10+40 @ W11.
7. So before/after quantity/date và customer communication cần thiết.
8. Kiểm không duplicate demand hoặc thêm supply giả.

Nếu action không được phép hoặc item bị fixed/excluded, ghi actual control và owner thay vì tự bỏ flags.

### 15.5. Chạy aATP extensions

Chỉ chạy methods/capabilities đã xác nhận:

- PAL207: supply đủ nhưng allocation 30.
- SUP207: supply 90, protected25 khỏi request này.
- ABC207: alternative P208 90 với scheduling riêng.
- BOP207: supply100→80 và priority A trước B.
- SBC: fixture planning/master/created-supply riêng.

Mỗi extension có opening/context độc lập. Main buffer 20 không tự cộng vào SUP207; main PO/production receipts không tự đưa vào BOP207.

### 15.6. Evidence pack

| Nhãn | Nội dung |
|---|---|
| E-SOLUTION | Product/release/check engine/methods và supported scope |
| E-MASTER | Material/plant/check data, sales/schedule controls |
| E-SCOPE | Stock/receipt/requirement categories, levels, horizon |
| E-SUPPLY | Source receipts, usable dates, status và remaining |
| E-DEMAND | Existing/own requirements và confirmations |
| E-SCHEDULE | Calendars/durations/route/shipping point/date chain |
| E-CHECK | Check inputs/intermediate/final results/proposal |
| E-ORDER | Persisted schedule lines và requested/confirmed quantities/dates |
| E-CONSTRAINT | PAL/SUP/ABC/SBC configuration/data/result trong scope |
| E-RECHECK | BOP/manual/check run, before/after và exceptions |
| E-DELIVERY | Actual delivery/GI trong extension nếu có |
| E-REPORT | Measures/grain/cutoff và quantity/date bridges |
| E-RESULT | Expected/actual, outcome, owners và việc còn lại |

Labels là ký hiệu học tập, không phải SAP object types.

### 15.7. Mẫu actual result

~~~text
Case/clone:
Environment/solution/release:
Order/item/requirement:
Material/plant/UoM:
Requested quantity/delivery/MAD:
Scope/horizon/methods:
Supply/demand snapshot và references:
Delivery agreements:
Proposal đã chọn:
Actual confirmed portions:
MAD/loading/GI/delivery dates:
Save/recheck/BOP times và run IDs:
Own-requirement/temporary-assignment context:
Intermediate constraint results:
Delivery execution nếu có:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN theo checkpoint:
Exceptions/owners:
Evidence:
~~~

## 16. Ma trận kiểm thử đề xuất

Đây là kế hoạch kiểm, chưa phải biên bản đã thực thi trên tenant.

| ID | Ca kiểm | Expected trọng tâm |
|---|---|---|
| T01 | Solution/release | Chốt basic ATP/aATP/external và methods thực sự bật |
| T02 | Check relevance | Material/item/schedule/requirements đúng scope |
| T03 | Scope categories | Stocks/receipts/requirements và quantity definitions rõ |
| T04 | Plant level | Không lấy P208 supply vào P207 khi chưa có allowed alternative |
| T05 | Baseline stock | Stock 70, buffer 20, OLD-A 30 → usable20 |
| T06 | Receipt usable dates | PO 50@W4, PROD 60@W7 sau processing theo fixture |
| T07 | Prior requirements | OLD-B 20/OLD-C 10 không bị bỏ hoặc nhân đôi |
| T08 | Cumulative profile | 20@W0,50@W4,100@W7 |
| T09 | Backward scheduling | W8→GIW6/loadingW5/MAD W4/planningW3 |
| T10 | Main partial | 50@delivery W8+40@delivery W11 |
| T11 | Main quantities | Ordered90/confirmed 90/on-time 50/late 40/unconfirmed 0 |
| T12 | Saved result | Schedule lines persisted đúng selected proposal |
| T13 | Forward scheduling | MAD W7→loadingW8/GIW9/delivery W11 |
| T14 | FULL207 | 90@W11, on-time0 |
| T15 | ONCE207 | 50 @ W8,40 unconfirmed, ordered vẫn90 |
| T16 | NO-FUTURE207 | 20 @ W8,70 chưa có date |
| T17 | Multi-item complete | Delivery grouping/agreement có expected riêng |
| T18 | Own-order recheck | Không trừ current requirement hai lần |
| T19 | Concurrency | Persisted promises không vượt nguồn theo rules |
| T20 | Temporary assignments | Session/proposal/publish states được tách |
| T21 | UoM conversion | Quantity/basis đúng khi extension không dùng EA |
| T22 | Sloc/batch/special stock | Scope riêng, không suy từ plant stock tổng |
| T23 | Quality/blocked stock | Eligibility đúng actual scope và execution controls |
| T24 | Receipt partial GR | Không cộng stock đã nhận và toàn open receipt trùng |
| T25 | Past-due receipt | Handling/status/date/freshness được giải thích |
| T26 | Horizon/RLT | Không coi confirmation sau horizon là firm supply mới |
| T27 | PAL207 | PAC90 nhưng final30 do allocation;60 unconfirmed |
| T28 | SUP207 | 90−25=65 cho request không được bảo vệ |
| T29 | Combined constraints | Actual method/period interaction có evidence |
| T30 | ABC207 | P208 90 @ W8, target product/plant/dates đúng |
| T31 | SBC extension | Created proposals/PPDS/check dates có fixture riêng |
| T32 | DELAY207 source | PO date W4 → W6, profile0@W4/50@W6/100@W7 |
| T33 | DELAY207 recheck | 50@W10+40 @ W11, total 90/on-time0 |
| T34 | BOP207 simulation | Proposed A 60 / B 20, chưa gọi order updated |
| T35 | BOP207 active | Saved A 60 / B 20, B20 unconfirmed |
| T36 | BOP exceptions | Locks/failures/scope không bị che bởi run finished |
| T37 | Manual/fixed controls | Authority và checks không bị bypass |
| T38 | Calendar/cut-off | Dates đúng durations, working times và zones |
| T39 | BPS/external scheduling | Schema/context/result mapping được chốt riêng |
| T40 | Delivery recheck | Không nhầm confirmation với GI/actual delivery |
| T41 | Source changes | Trigger/recheck/history giữ đủ |
| T42 | Reporting | On-time55,56% khác total100%, không nhân rows |
| T43 | API timeout/retry | Target commit đọc trước, không tạo demand đôi |
| T44 | Customer communication | Quantity/date/version mới phản ánh saved result |
| T45 | Roles/authorization | Sales/planning/ATP owner thực hiện đúng scope |
| T46 | Final handoff | Expected/actual/gaps/owners đầy đủ |

Extensions chưa đủ data/capability/quyền ghi BLOCKED/NOT RUN. Không dùng main product check để đánh resource feasibility, actual delivery hoặc FI đã PASS.

## 17. Bài tập độc lập

### 17.1. Quy ước

Dùng ATP207 và lịch Wn trừ khi đề ghi clone. Mọi durations là ngày làm việc lab. Các câu độc lập; không cộng supplies hoặc confirmations của các clones với nhau.

### 17.2. Đề bài

**A — Đọc ngày.** Khách yêu cầu delivery W8, transit 2, loading 1, pick/pack 1, planning lead 2 từ loading. Tính GI/loading/MAD/transport planning. Vì sao không kiểm availability lần đầu tại W8?

**B — Profile.** Stock 70, buffer không được hứa 20, OLD-A 30; tại W4 có PO 50 và OLD-B 20; tại W7 có PROD 60 và OLD-C 10. Tính cumulative tại W0/W4/W7. Có cộng ba balances thành 170 không?

**C — Main partial.** Request 90 tại delivery W8 và partial được phép. Tính quantity/date portions, on-time/late/unconfirmed và residual cuối. Có thể nói 90 đều đúng hạn không?

**D — Full-later và one-time.** Cùng profile nhưng clone chỉ nhận một lần đủ 90; clone khác chỉ lấy requested-date proposal. Kết quả hai clones khác main thế nào? Ordered quantity có tự giảm theo confirmation không?

**E — PO trễ.** Tại W1, PO 50 lùi usable date W4 → W6, các demands/PROD giữ nguyên. Tính profile và expected dates sau recheck. Nếu chỉ source PO đổi mà chưa check thì saved order đã đổi chắc chắn chưa?

**F — PAL/SUP.** Hai clones độc lập: PAL có PAC 90 nhưng allocation 30, không có kỳ khác; SUP có supply 90 và 25 bảo vệ cho nhóm khác. Tính final quantities theo fixture. Có được gọi cả hai là warehouse thiếu hàng không?

**G — ABC.** P207 không supply; P208 có 90 tại W3 với pick 1/load 1/transit 3 và planning 2 từ loading. Nếu alternative được phép, delivery date nào? Cần kiểm gì ngoài date?

**H — BOP.** A 60/B 40 đã confirmed từ supply 100. Supply còn 80, không future supply; policy giữ A 60 trước. Kết quả active? Simulation đúng đã đủ chứng minh orders được đổi chưa?

**I — Schedule-line export.** Export lặp requested 90 trên hai rows có confirmed 50 và 40. Report báo requested 180/confirmed 90. Cần sửa order quantity thành 45 hay sửa grain/measure?

**J — Horizon.** Một order được confirm sau replenishment horizon nhưng chưa có firm PO/production receipt tương ứng. Có được báo supply đã tồn tại hoặc goods receipt đã post không? Cần evidence nào?

**K — Delivery.** SO207 confirmed 50 tại W8 và 40 tại W11, chưa có delivery/GI. Có được báo actual delivered 90 hoặc cash/revenue theo confirmation không?

### 17.3. Tự đối chiếu

| Câu | Checkpoint |
|---|---|
| A | GI W6, loading W5, MAD W4, transport planning W3. Availability cần tại MAD để còn thời gian logistics trước delivery W8. |
| B | 20/50/100. Không cộng cumulative snapshots thành 170. Nguồn cuối 180 trừ buffer/prior use 80 còn 100 trước SO207. |
| C | 50 tại W8 và 40 tại W11. Total 90, on-time 50, late 40, unconfirmed 0, residual 10. On-time ratio ≈ 55,56%, không phải 100%. |
| D | FULL: 90 tại W11; ONCE: 50 tại W8 và 40 unconfirmed. Ordered 90 không tự giảm; change/cancel cần business action riêng. |
| E | W4 = 0, W6 = 50, W7 = 100. Sau recheck: 50 với MAD W6 → delivery W10, 40 với MAD W7 → W11. Chưa recheck không chứng minh saved confirmations đã đổi. |
| F | PAL: 30 confirmed/60 unconfirmed; SUP: 65 confirmed/25 unconfirmed. Đọc constraint results; physical supply có thể đủ nhưng business constraints hạn chế. |
| G | MAD W3 → loading W4 → GI W5 → delivery W8. Kiểm allowed plant/product/route/UoM/price/tax/target representation/save. |
| H | A 60/B 20, B còn 20 unconfirmed, total 80. Simulation chưa cập nhật persisted orders; cần active/publish result và readback. |
| I | Sửa report grain/measure; ordered 90 và confirmed 50 + 40 = 90. Không sửa source đúng để khớp export sai. |
| J | Không. Đọc horizon/replenishment policy, method result và actual supply documents. Confirmation theo assumption không chứng minh GR/firm procurement. |
| K | Không. Main actual delivered 0 và chưa GI/billing/FI/payment. Confirmation là promise, không phải shipment hoặc financial posting. |

### 17.4. Viết bridge main

~~~text
Before SO207:
W0 available: 20.
W4 available: 50.
W7 available: 100.

SO207:
Need 90 tại delivery W8 → requested MAD W4.
Allocate 50 từ profile tại W4 → delivery W8.
Allocate 40 tại W7 → delivery W11.
Total confirmed: 90.
Residual tại W7: 100 − 90 = 10.

On-time 50 + late 40 + unconfirmed 0 = requested 90.
~~~

Không cộng requested 90, confirmed 90 và physical stock 70 thành 250. Chúng là measures khác nhau của nhu cầu, promise và inventory.

### 17.5. Câu hỏi giải thích

1. Vì sao stock đủ không luôn confirm đủ cho customer?
2. Vì sao receipt trước delivery date vẫn có thể quá trễ?
3. Vì sao ordered/confirmed/delivered quantities khác nhau?
4. Vì sao scope phải nêu receipt type/status/usable date?
5. Vì sao own-requirement context quan trọng khi recheck?
6. Vì sao total confirmation 100% chưa nói được on-time?
7. Vì sao PAL và SUP cần đọc riêng từ PAC?
8. Vì sao ABC phải kiểm lại logistics/organization context?
9. Vì sao BOP simulation khác active update?
10. Vì sao future planned supply không bằng physical receipt?

Trả lời bằng source elements, check methods và actual saved schedule lines; không chỉ dùng từ “ATP”.

## 18. Nghiệm thu và quản trị thay đổi

### 18.1. Điều kiện đạt

1. Solution/release/methods được xác nhận.
2. Order/material/plant/UoM/check relevance đúng.
3. Scope stocks/receipts/requirements và horizon rõ.
4. Source usable dates/status/prior commitments đúng.
5. Scheduling dates/calendars/durations khớp.
6. Requested/confirmed quantity/date portions được đọc đúng.
7. Proposal đã chọn và persisted result khớp.
8. Advanced constraints/alternatives/supply creation có evidence nếu dùng.
9. Recheck/BOP changes có run/history/actual update.
10. Execution và financial steps được tách khỏi promise.
11. Report measures/grain/cutoff đúng.
12. Gaps/blocked/not-run có owner và next action.

Không yêu cầu mọi request phải được confirm đủ hoặc đúng hạn. Một shortage đúng theo supply/policy là kết quả hợp lệ nếu được giải thích và xử lý theo nghiệp vụ.

### 18.2. Outcomes

- **PASS:** đủ preconditions, actual quantity/date/method/saved result đạt expected và evidence đủ.
- **FAIL:** đủ điều kiện nhưng quantity/date/control/report sai.
- **BLOCKED:** thiếu data/master/capability/quyền hoặc condition cần thiết.
- **NOT RUN:** chưa thực hiện bước/extension.

Không đánh ATP207 FAIL vì 40 muộn nếu fixture expected 40 tại W11. Không đánh PASS chỉ vì total 90 khi date phải là 50 tại W8 và 40 tại W11 nhưng actual là 90 tại W11.

### 18.3. Mẫu defect

~~~text
Title: [method/date/quantity/state][case] Sai lệch cụ thể
Environment/solution/release:
Order/item/requirement:
Material/plant/UoM:
Requested qty/delivery/MAD:
Scope/rule/method/horizon:
Source stock/receipts/requirements:
Scheduling/calendars/cut-off:
Expected portions:
Actual persisted portions:
Proposal/save/recheck/BOP references:
Source changes/time:
Delivery/execution state nếu có:
Impact:
Evidence:
Owner Sales/planning/ATP/logistics/integration/report:
Tiêu chí đóng:
~~~

Ví dụ: “DELAY207 có PO usable W6 nhưng SO207 vẫn 50 tại delivery W8 sau active recheck; expected 50 tại W10. Cần kiểm scope/source freshness và run result”. Mô tả gắn source change với actual persisted dates.

### 18.4. Mẫu bàn giao

~~~text
Case/clone:
Environment/product/deployment/release:
Availability engine/methods:
Material/plant/UoM/order/item:
Checking scope/horizon:
Supply/demand snapshots và source references:
Calendars/durations/date chain:
Requested quantity/date/MAD:
Confirmed portions và on-time/late/unconfirmed:
Delivery agreement/proposal selection:
Constraints/alternatives/created supply:
Recheck/BOP/manual changes:
Execution scope/status:
Report metrics/grain/cutoff:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN:
Exceptions/owners:
Evidence:
Việc tiếp theo:
~~~

Sales owner chịu yêu cầu/communication; planning/procurement/production owners chịu supply dates; ATP functional owner chịu check rules/constraints; logistics chịu scheduling/execution; integration chịu dữ liệu/feedback; analytics owner chịu measures. Process owner tập hợp kết quả, không tự thay đổi supply/policy để xóa shortage.

## 19. Tài liệu tham khảo

Chọn đúng product/deployment/release và methods. ATP207, Wn, quantities, durations và policies là dữ liệu học tập, không phải availability của tenant hoặc cam kết giao hàng thật.

- [Advanced Available-to-Promise — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/1346535cf2bc410db7215ae85d8e7534.html?locale=en-US): request/confirmation và aATP capabilities.
- [Acquiring a Basic Understanding of Available-to-Promise — SAP Learning](https://learning.sap.com/courses/performing-the-availability-check/acquiring-a-basic-understanding-of-available-to-promise-atp-_ae470c8e-1483-46ce-b5cc-e80647e8a32b): cumulative ATP, MAD và delivery agreements.
- [Scope of Availability Check — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/d0960a564b52fb37e10000000a44147b.html): stocks/receipts/requirements và scope controls.
- [Product Availability Check — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8308e6d301d54584a33cd04a9861bc52/86990a56d448792de10000000a44538d.html): PAC confirmation, scheduling và levels.
- [Delivery and Transportation Scheduling — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/9dbdba53422bb54ce10000000a174cb4.html): dates, durations và calendars.
- [Scheduling of Dates for the Product Availability Check — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/2a22645473c50d4ee10000000a423f68.html?locale=zh-CN&state=PRODUCTION&version=2608.500): backward calculation và material availability date.
- [Delivery Options — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/7ddf05566d667c65e10000000a44147b.html): one-time/full/proposed confirmation options.
- [Product Allocation — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/cfc8aa5747c46c10e10000000a441470.html?locale=en-US): characteristic/time-period allocation.
- [Supply Protection — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/c4b704762cbd4611a3ee2dc00c7a7277.html): bảo vệ quantity theo nhóm.
- [Alternative-Based Confirmation — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/61ce286def63461487ee039b7c375070.html): alternatives cho plant/location/product.
- [Outlining Supply Creation-Based Confirmation — SAP Learning](https://learning.sap.com/courses/exploring-aatp-in-sap-s-4hana/outlining-supply-based-confirmation-sbc-): integration với PP/DS và supply creation.
- [Backorder Processing — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/73a1a457ef816b10e10000000a441470.html): re-evaluation khi supply/demand thay đổi.
- [Interactive Backorder Processing and aATP Check Methods — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/0c69b09fe6944397a2c0875775b1080b.html): manual checks/temporary assignments/publish semantics.

Tài liệu mô tả cơ chế. Nghiệm thu cần source snapshots, check results, actual saved confirmations và dates cùng scope, time basis và references.
